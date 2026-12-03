<?php
// Beds2Bytes API: single entry point. .htaccess sends every /api/... request here.
declare(strict_types=1);

require __DIR__ . '/lib/http.php';
require __DIR__ . '/lib/db.php';
require __DIR__ . '/lib/auth.php';
require __DIR__ . '/lib/cases.php';
require __DIR__ . '/lib/simulations.php';
require __DIR__ . '/lib/images.php';
require __DIR__ . '/lib/sync.php';

const ROUTES = [
    // method, path pattern (after /api/), handler
    ['GET',    'users/me',                    'users_me'],

    ['GET',    'cases',                       'cases_list'],
    ['POST',   'cases',                       'cases_create'],
    ['GET',    'cases/(\d+)',                 'cases_get'],
    ['PATCH',  'cases/(\d+)',                 'cases_update'],
    ['DELETE', 'cases/(\d+)',                 'cases_delete'],

    ['GET',    'simulations',                 'sims_list_active'],
    ['POST',   'simulations',                 'sims_create'],
    ['GET',    'simulations/user',            'sims_list_mine'],
    ['GET',    'simulations/(\d+)',           'sims_get'],
    ['PATCH',  'simulations/(\d+)',           'sims_update'],
    ['DELETE', 'simulations/(\d+)',           'sims_delete'],
    ['POST',   'simulations/(\d+)/join',      'sims_join'],

    ['GET',    'simulations/(\d+)/state',     'sync_poll'],
    ['POST',   'simulations/(\d+)/state',     'sync_save'],
    ['POST',   'simulations/(\d+)/lock',      'sync_lock'],
    ['POST',   'simulations/(\d+)/reset',     'sync_reset'],

    ['GET',    'rooms/(\d+)/images',          'images_list'],
    ['POST',   'rooms/(\d+)/images',          'images_upload'],
    ['DELETE', 'rooms/(\d+)/images',          'images_delete'],
];

/** The request path relative to the api/ folder, without slashes at the ends: "cases/1". */
function route_path(): string
{
    $path = rawurldecode(parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?? '/');
    $base = api_base_path();
    foreach ([$base . '/index.php', $base] as $prefix) {
        if ($prefix !== '' && str_starts_with($path, $prefix)) {
            $path = substr($path, strlen($prefix));
            break;
        }
    }
    return trim($path, '/');
}

function dispatch(): never
{
    $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
    $path = route_path();
    $allowed = [];
    foreach (ROUTES as [$routeMethod, $pattern, $handler]) {
        if (!preg_match('#^' . $pattern . '$#', $path, $m)) {
            continue;
        }
        if ($routeMethod !== $method) {
            $allowed[] = $routeMethod;
            continue;
        }
        $handler(...array_map('intval', array_slice($m, 1)));
    }
    if ($allowed) {
        header('Allow: ' . implode(', ', $allowed));
        fail(405, 'Method not allowed');
    }
    fail(404, 'Not found');
}

try {
    dispatch();
} catch (HttpError $e) {
    send_json(['detail' => $e->getMessage()] + $e->extra, $e->status);
} catch (Throwable $e) {
    error_log('Beds2Bytes API: ' . $e);
    send_json(['detail' => 'Internal server error'], 500);
}
