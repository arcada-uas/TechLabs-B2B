<?php
// /simulations: list, open, join (students), create/edit/delete (staff).
declare(strict_types=1);

/** A simulation as JSON. The passphrase is only included for staff. */
function sim_out(array $sim, ?array $case = null, ?bool $joined = null): array
{
    $out = [
        'id' => (int) $sim['id'],
        'user_id' => (int) $sim['user_id'],
        'case_id' => (int) $sim['case_id'],
        'name' => $sim['name'],
        'state' => (bool) $sim['state'],
        'run' => (int) $sim['run'],
        'created_at' => iso_time($sim['created_at']),
        'updated_at' => iso_time($sim['updated_at']),
    ];
    if (current_user()['staff']) {
        $out['passphrase'] = $sim['passphrase'];
    }
    if ($case !== null) {
        $out['case'] = case_out($case);
    }
    if ($joined !== null) {
        $out['joined'] = $joined;
    }
    return $out;
}

function find_sim(int $id): array
{
    $sim = q('SELECT * FROM simulations WHERE id = ?', [$id])->fetch();
    if (!$sim) {
        fail(404, 'Simulation not found');
    }
    return $sim;
}

/** Cases by id for the given simulations, in one query. */
function cases_for(array $sims): array
{
    $ids = array_values(array_unique(array_map(fn ($s) => (int) $s['case_id'], $sims)));
    if (!$ids) {
        return [];
    }
    $rows = q('SELECT * FROM cases WHERE id IN (' . implode(',', array_fill(0, count($ids), '?')) . ')', $ids)->fetchAll();
    return array_column($rows, null, 'id');
}

// GET /simulations: active simulations, each with its case and whether the caller can open it
function sims_list_active(): never
{
    $user = current_user();
    $sims = q('SELECT * FROM simulations WHERE state = 1 ORDER BY id')->fetchAll();
    $cases = cases_for($sims);
    $joined = array_flip(q(
        'SELECT simulation_id FROM simulation_participants WHERE user_id = ?',
        [$user['id']],
    )->fetchAll(PDO::FETCH_COLUMN));

    send_json(array_map(
        fn ($s) => sim_out($s, $cases[$s['case_id']], $user['staff'] || isset($joined[$s['id']])),
        $sims,
    ));
}

// GET /simulations/user: simulations created by the caller
function sims_list_mine(): never
{
    $user = current_user();
    $sims = q('SELECT * FROM simulations WHERE user_id = ? ORDER BY id', [$user['id']])->fetchAll();
    $cases = cases_for($sims);
    send_json(array_map(fn ($s) => sim_out($s, $cases[$s['case_id']]), $sims));
}

// GET /simulations/{id}
function sims_get(int $id): never
{
    $sim = accessible_sim($id);
    send_json(sim_out($sim, find_case((int) $sim['case_id'])));
}

// POST /simulations/{id}/join  {"passphrase": "..."}: once per student
function sims_join(int $id): never
{
    $user = current_user();
    $sim = q('SELECT * FROM simulations WHERE id = ?', [$id])->fetch();
    if (!$sim || !$sim['state']) {
        fail(404, 'Simulation not found or not active');
    }
    if ($user['staff']) {
        send_json(['message' => "Teachers and admins don't need to join", 'simulation_id' => $id]);
    }
    $passphrase = body_text(json_body(), 'passphrase', 255) ?? '';
    if (!hash_equals($sim['passphrase'], $passphrase)) {
        fail(403, 'Wrong passphrase');
    }
    q(
        'INSERT INTO simulation_participants (simulation_id, user_id) VALUES (?, ?)
         ON DUPLICATE KEY UPDATE id = id',
        [$id, $user['id']],
    );
    send_json(['message' => "Joined simulation {$sim['name']}", 'simulation_id' => $id]);
}

// POST /simulations  {"case_id", "name", "passphrase"?, "state"?}
function sims_create(): never
{
    $user = require_staff();
    $body = json_body();
    $caseId = body_id($body, 'case_id', required: true);
    $name = body_text($body, 'name', 255, required: true, allowEmpty: false);
    $passphrase = body_text($body, 'passphrase', 255) ?? 'beds2bytes';
    $state = body_bool($body, 'state') ?? true;

    find_case($caseId);
    q(
        'INSERT INTO simulations (user_id, case_id, name, passphrase, state) VALUES (?, ?, ?, ?, ?)',
        [$user['id'], $caseId, $name, $passphrase, (int) $state],
    );
    $sim = find_sim((int) db()->lastInsertId());
    send_json(sim_out($sim, find_case($caseId)), 201);
}

// PATCH /simulations/{id}: only the fields sent, e.g. {"state": false} to deactivate
function sims_update(int $id): never
{
    require_staff();
    find_sim($id);
    $body = json_body();

    $sets = [];
    $params = [];
    if (($v = body_text($body, 'name', 255, allowEmpty: false)) !== null) {
        $sets[] = 'name = ?';
        $params[] = $v;
    }
    if (($v = body_text($body, 'passphrase', 255)) !== null) {
        $sets[] = 'passphrase = ?';
        $params[] = $v;
    }
    if (($v = body_bool($body, 'state')) !== null) {
        $sets[] = 'state = ?';
        $params[] = (int) $v;
    }
    if (($v = body_id($body, 'case_id')) !== null) {
        find_case($v);
        $sets[] = 'case_id = ?';
        $params[] = $v;
    }

    if ($sets) {
        q('UPDATE simulations SET ' . implode(', ', $sets) . ' WHERE id = ?', [...$params, $id]);
    }
    $sim = find_sim($id);
    send_json(sim_out($sim, find_case((int) $sim['case_id'])));
}

// DELETE /simulations/{id}: with its participants, live state and images
function sims_delete(int $id): never
{
    require_staff();
    $sim = find_sim($id);
    q('DELETE FROM simulations WHERE id = ?', [$id]);
    delete_sim_images($id);
    send_json(['message' => "Simulation \"{$sim['name']}\" deleted"]);
}
