<?php
// Live sync of a simulation run by polling (the host has no WebSockets).
//
// sim_state holds the latest value of each vital sign and journal. Every change takes
// the next simulations.sync_version, so a client polls "everything after version N".
// Versions are handed out under a row lock on the simulation and committed in order,
// so a poll never skips a change.
//
// Journals have an edit lock: one editor per profession journal. The editor's polls
// renew it; it expires LOCK_SECONDS after the last renewal or save.
// "Start new run" deletes the state and increases simulations.run; a client polling
// with an old run number gets the full state again.
declare(strict_types=1);

const VITAL_KEYS = ['hr-value', 'spo2-value', 'nibp-value-high', 'nibp-value-low', 'glucose-value', 'temp-value'];
const JOURNALS = ['nurse_notes', 'phys_notes', 'ergo_notes'];
const LOCK_SECONDS = 15;
const JOURNAL_MAX_CHARS = 100000;

function journal_key(string $journal): string
{
    return 'journal:' . $journal;
}

function parse_journal(mixed $journal): string
{
    if (!is_string($journal) || !in_array($journal, JOURNALS, true)) {
        fail(422, "Field 'journal' must be one of: " . implode(', ', JOURNALS));
    }
    return $journal;
}

/** Current journal locks: [journal => ['user' => ..., 'mine' => bool, 'expires_in' => seconds]] */
function journal_locks(int $simId): array
{
    $rows = q(
        "SELECT s.state_key, s.lock_user_id, u.username,
                GREATEST(TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(), s.lock_until), 0) AS expires_in
         FROM sim_state s JOIN users u ON u.id = s.lock_user_id
         WHERE s.simulation_id = ? AND s.lock_until > UTC_TIMESTAMP()",
        [$simId],
    )->fetchAll();
    $locks = [];
    foreach ($rows as $r) {
        $locks[substr($r['state_key'], strlen('journal:'))] = [
            'user' => $r['username'],
            'mine' => (int) $r['lock_user_id'] === current_user()['id'],
            'expires_in' => (int) $r['expires_in'],
        ];
    }
    return $locks;
}

/** 409 if the client is still on an older run (a teacher started a new one). */
function check_run(array $body, int $run): void
{
    if (array_key_exists('run', $body) && $body['run'] !== $run) {
        fail(409, 'A new run has started, reload the simulation', ['run' => $run]);
    }
}

// GET /simulations/{id}/state?since=N&run=R&holding=<journal>
// Changes after version N. If R isn't the current run (or is missing), the full state.
// holding: the journal this client is editing; renews its lock.
function sync_poll(int $simId): never
{
    $user = current_user();
    $sim = accessible_sim($simId);
    $run = (int) $sim['run'];
    $since = query_int('since', 0);
    $full = query_int('run') !== $run;
    if ($full) {
        $since = 0;
    }

    $holding = $_GET['holding'] ?? '';
    if ($holding !== '') {
        q(
            'UPDATE sim_state SET lock_until = UTC_TIMESTAMP() + INTERVAL ' . LOCK_SECONDS . ' SECOND
             WHERE simulation_id = ? AND state_key = ? AND lock_user_id = ? AND lock_until > UTC_TIMESTAMP()',
            [$simId, journal_key(parse_journal($holding)), $user['id']],
        );
    }

    $changes = q(
        'SELECT s.state_key AS `key`, s.value, s.version, u.username AS updated_by
         FROM sim_state s LEFT JOIN users u ON u.id = s.updated_by
         WHERE s.simulation_id = ? AND s.version > ? AND s.value IS NOT NULL
         ORDER BY s.version',
        [$simId, $since],
    )->fetchAll();

    $version = $since;
    foreach ($changes as &$c) {
        $c['version'] = (int) $c['version'];
        $version = max($version, $c['version']);
    }
    unset($c);

    send_json([
        'run' => $run,
        'full' => $full,
        'version' => $version,
        'changes' => $changes,
        'locks' => (object) journal_locks($simId),
    ]);
}

// POST /simulations/{id}/state  {"key": "hr-value" | "journal:nurse_notes", "value": "...", "run"?: R, "release"?: true}
// Vital signs: staff only. Journals: the caller must hold the lock, or take it if nobody does;
// "release": true saves and frees the lock in one request.
function sync_save(int $simId): never
{
    $user = current_user();
    accessible_sim($simId);
    $body = json_body();
    $key = $body['key'] ?? null;

    if (in_array($key, VITAL_KEYS, true)) {
        require_staff();
        $value = body_text($body, 'value', 16, required: true, allowEmpty: false);
        if (!is_numeric($value)) {
            fail(422, 'A vital sign must be a number');
        }
        $journal = null;
    } elseif (is_string($key) && str_starts_with($key, 'journal:')) {
        $journal = parse_journal(substr($key, strlen('journal:')));
        $value = body_text($body, 'value', JOURNAL_MAX_CHARS, required: true);
    } else {
        fail(422, "Unknown key, use a vital sign or 'journal:<journal>'");
    }

    $result = transaction(function () use ($simId, $key, $value, $journal, $user, $body) {
        $sim = q('SELECT run, sync_version FROM simulations WHERE id = ? FOR UPDATE', [$simId])->fetch();
        check_run($body, (int) $sim['run']);

        if ($journal !== null) {
            $lock = q(
                'SELECT s.lock_user_id, u.username FROM sim_state s JOIN users u ON u.id = s.lock_user_id
                 WHERE s.simulation_id = ? AND s.state_key = ? AND s.lock_until > UTC_TIMESTAMP() FOR UPDATE',
                [$simId, $key],
            )->fetch();
            if ($lock && (int) $lock['lock_user_id'] !== $user['id']) {
                fail(409, "{$lock['username']} is editing this journal", ['locked_by' => $lock['username']]);
            }
        }

        $version = (int) $sim['sync_version'] + 1;
        q('UPDATE simulations SET sync_version = ? WHERE id = ?', [$version, $simId]);

        if ($journal !== null) {
            // Saving also takes / renews the lock, or frees it with "release": true (leaving the page)
            $release = ($body['release'] ?? false) === true;
            q(
                'INSERT INTO sim_state (simulation_id, state_key, value, version, updated_by, lock_user_id, lock_until)
                 VALUES (?, ?, ?, ?, ?, ?, IF(?, NULL, UTC_TIMESTAMP() + INTERVAL ' . LOCK_SECONDS . ' SECOND))
                 ON DUPLICATE KEY UPDATE value = VALUES(value), version = VALUES(version),
                    updated_by = VALUES(updated_by), lock_user_id = VALUES(lock_user_id), lock_until = VALUES(lock_until)',
                [$simId, $key, $value, $version, $user['id'], $release ? null : $user['id'], (int) $release],
            );
        } else {
            q(
                'INSERT INTO sim_state (simulation_id, state_key, value, version, updated_by)
                 VALUES (?, ?, ?, ?, ?)
                 ON DUPLICATE KEY UPDATE value = VALUES(value), version = VALUES(version), updated_by = VALUES(updated_by)',
                [$simId, $key, $value, $version, $user['id']],
            );
        }
        return ['run' => (int) $sim['run'], 'version' => $version];
    });
    send_json($result);
}

// POST /simulations/{id}/lock  {"journal": "nurse_notes", "action": "acquire" | "release", "run"?: R}
// acquire answers with the journal's current text (null if nobody has written in it this run).
function sync_lock(int $simId): never
{
    $user = current_user();
    accessible_sim($simId);
    $body = json_body();
    $journal = parse_journal($body['journal'] ?? null);
    $key = journal_key($journal);
    $action = $body['action'] ?? null;

    if ($action === 'release') {
        $released = q(
            'UPDATE sim_state SET lock_user_id = NULL, lock_until = NULL
             WHERE simulation_id = ? AND state_key = ? AND lock_user_id = ?',
            [$simId, $key, $user['id']],
        )->rowCount() > 0;
        send_json(['journal' => $journal, 'released' => $released]);
    }
    if ($action !== 'acquire') {
        fail(422, "Field 'action' must be 'acquire' or 'release'");
    }

    $current = transaction(function () use ($simId, $key, $user, $body) {
        $sim = q('SELECT run FROM simulations WHERE id = ? FOR UPDATE', [$simId])->fetch();
        check_run($body, (int) $sim['run']);
        // A journal nobody has written yet gets a lock-only row (value NULL, version 0)
        q(
            'INSERT INTO sim_state (simulation_id, state_key, value, version) VALUES (?, ?, NULL, 0)
             ON DUPLICATE KEY UPDATE id = id',
            [$simId, $key],
        );
        $lock = q(
            'SELECT s.lock_user_id, u.username FROM sim_state s LEFT JOIN users u ON u.id = s.lock_user_id
             WHERE s.simulation_id = ? AND s.state_key = ? AND s.lock_until > UTC_TIMESTAMP() FOR UPDATE',
            [$simId, $key],
        )->fetch();
        if ($lock && (int) $lock['lock_user_id'] !== $user['id']) {
            fail(409, "{$lock['username']} is editing this journal", ['locked_by' => $lock['username']]);
        }
        q(
            'UPDATE sim_state SET lock_user_id = ?, lock_until = UTC_TIMESTAMP() + INTERVAL ' . LOCK_SECONDS . ' SECOND
             WHERE simulation_id = ? AND state_key = ?',
            [$user['id'], $simId, $key],
        );
        // The current text, so the editor starts from the latest version without another poll
        return q('SELECT value, version FROM sim_state WHERE simulation_id = ? AND state_key = ?', [$simId, $key])->fetch();
    });
    send_json([
        'journal' => $journal,
        'locked_by' => $user['username'],
        'expires_in' => LOCK_SECONDS,
        'value' => $current['value'],   // null: nobody has written in it this run
    ]);
}

// POST /simulations/{id}/reset: start a new run (vitals back to base values, empty journals)
function sync_reset(int $simId): never
{
    require_staff();
    find_sim($simId);
    $run = transaction(function () use ($simId) {
        $run = (int) q('SELECT run FROM simulations WHERE id = ? FOR UPDATE', [$simId])->fetchColumn() + 1;
        q('DELETE FROM sim_state WHERE simulation_id = ?', [$simId]);
        q('UPDATE simulations SET run = ?, sync_version = 0 WHERE id = ?', [$run, $simId]);
        return $run;
    });
    send_json(['run' => $run]);
}
