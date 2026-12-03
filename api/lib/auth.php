<?php
// Who is calling: the SSO username from Apache, and whether they are staff.
declare(strict_types=1);

/**
 * The SSO username. Apache's SSO module sets REMOTE_USER; after the internal
 * rewrite to index.php it can arrive as REDIRECT_REMOTE_USER instead.
 * Without either, the dev settings in config.php may supply one (local testing only).
 */
function current_username(): string
{
    static $name = null;
    if ($name !== null) {
        return $name;
    }
    $user = $_SERVER['REMOTE_USER'] ?? $_SERVER['REDIRECT_REMOTE_USER'] ?? '';
    if ($user === '') {
        $user = dev_username();
    }
    $user = strtolower(trim((string) $user));
    if ($user === '') {
        fail(401, 'Not logged in');
    }
    if (strlen($user) > 64 || !preg_match('/^[a-z0-9._@-]+$/', $user)) {
        fail(401, 'Unsupported username');
    }
    return $name = $user;
}

/** Local testing only: X-Dev-User header, b2b_dev_user cookie, or the configured default. */
function dev_username(): string
{
    $dev = config()['dev'] ?? [];
    if (empty($dev['enabled'])) {
        return '';
    }
    $user = $_SERVER['HTTP_X_DEV_USER'] ?? $_COOKIE['b2b_dev_user'] ?? $dev['user'] ?? '';
    return is_string($user) ? $user : '';
}

/** Staff (teachers/admins) are listed in admins.php. */
function staff_list(): array
{
    static $list = null;
    if ($list === null) {
        $file = __DIR__ . '/../admins.php';
        if (!is_file($file)) {
            fail(500, 'api/admins.php is missing, copy admins.example.php and fill it in');
        }
        $list = array_map(fn ($u) => strtolower(trim((string) $u)), require $file);
    }
    return $list;
}

/** The caller as ['id' => int, 'username' => string, 'staff' => bool]. Creates the users row on first visit. */
function current_user(): array
{
    static $user = null;
    if ($user !== null) {
        return $user;
    }
    $username = current_username();
    $id = q('SELECT id FROM users WHERE username = ?', [$username])->fetchColumn();
    if ($id === false) {
        // ON DUPLICATE: two first requests at the same time
        q('INSERT INTO users (username) VALUES (?) ON DUPLICATE KEY UPDATE id = LAST_INSERT_ID(id)', [$username]);
        $id = db()->lastInsertId();
    }
    return $user = [
        'id' => (int) $id,
        'username' => $username,
        'staff' => in_array($username, staff_list(), true),
    ];
}

function require_staff(): array
{
    $user = current_user();
    if (!$user['staff']) {
        fail(403, 'Only teachers and admins can do this');
    }
    return $user;
}

function has_joined(int $simId): bool
{
    $user = current_user();
    if ($user['staff']) {
        return true;
    }
    return (bool) q(
        'SELECT 1 FROM simulation_participants WHERE simulation_id = ? AND user_id = ?',
        [$simId, $user['id']],
    )->fetchColumn();
}

/** The simulation row; 404 if it doesn't exist, 403 if a student hasn't joined it. */
function accessible_sim(int $simId): array
{
    $sim = q('SELECT * FROM simulations WHERE id = ?', [$simId])->fetch();
    if (!$sim) {
        fail(404, 'Simulation not found');
    }
    if (!has_joined($simId)) {
        fail(403, 'Join the simulation with its passphrase first');
    }
    return $sim;
}

// GET /users/me
function users_me(): never
{
    $user = current_user();
    send_json([
        'id' => $user['id'],
        'username' => $user['username'],
        'role' => $user['staff'] ? 'staff' : 'student',
        'is_staff' => $user['staff'],
    ]);
}
