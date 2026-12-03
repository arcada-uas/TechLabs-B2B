<?php
// Router for PHP's built-in server (local testing only; it ignores .htaccess).
// Mirrors production: the app is served under /~bistromd/b2b/, the API under .../api/.
//
//   php -S 0.0.0.0:3000 -t v2 v2/dev/router.php
//   then open http://localhost:3000/  (switch user: /~bistromd/b2b/dev-user?as=<name>)
declare(strict_types=1);

const PREFIX = '/~bistromd/b2b';
$root = dirname(__DIR__);
$path = rawurldecode(parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH) ?? '/');

if ($path === '/' || $path === PREFIX) {
    header('Location: ' . PREFIX . '/');
    exit;
}
if (!str_starts_with($path, PREFIX . '/')) {
    http_response_code(404);
    echo 'Not found (the app lives under ' . PREFIX . '/)';
    exit;
}
$rel = substr($path, strlen(PREFIX));

// Dev only: pick who you are in this browser, e.g. /~bistromd/b2b/dev-user?as=student1
// (sets the b2b_dev_user cookie; without it you are the default user from config.php)
if ($rel === '/dev-user') {
    $as = strtolower(trim((string) ($_GET['as'] ?? '')));
    if ($as === '') {
        setcookie('b2b_dev_user', '', ['expires' => 1, 'path' => PREFIX . '/']);
    } elseif (preg_match('/^[a-z0-9._@-]{1,64}$/', $as)) {
        setcookie('b2b_dev_user', $as, ['path' => PREFIX . '/', 'samesite' => 'Lax']);
    }
    header('Location: ' . PREFIX . '/simulations/');
    exit;
}

// What .htaccess denies on the server
if (preg_match('#^/(api/lib/|api/(config|config\.example|admins|admins\.example)\.php$|dev/|sql/)#', $rel)) {
    http_response_code(403);
    exit;
}

// API: everything under /api/ that isn't an uploaded image goes to index.php
if (str_starts_with($rel, '/api/') && !preg_match('#^/api/uploads/\d+/[0-9a-f]+\.(png|jpg|gif|webp)$#', $rel)) {
    $_SERVER['SCRIPT_NAME'] = PREFIX . '/api/index.php';
    $_SERVER['SCRIPT_FILENAME'] = $root . '/api/index.php';
    chdir($root . '/api');
    require $root . '/api/index.php';
    exit;
}

// Static files
$file = $root . $rel;
if (is_dir($file)) {
    if (!str_ends_with($rel, '/')) {
        header('Location: ' . PREFIX . $rel . '/');
        exit;
    }
    $file .= 'index.html';
}
if (!is_file($file)) {
    http_response_code(404);
    echo 'Not found';
    exit;
}
$types = ['html' => 'text/html; charset=utf-8', 'css' => 'text/css', 'js' => 'text/javascript',
          'png' => 'image/png', 'jpg' => 'image/jpeg', 'gif' => 'image/gif', 'webp' => 'image/webp',
          'svg' => 'image/svg+xml', 'json' => 'application/json', 'md' => 'text/plain; charset=utf-8'];
header('Content-Type: ' . ($types[strtolower(pathinfo($file, PATHINFO_EXTENSION))] ?? 'application/octet-stream'));
readfile($file);
