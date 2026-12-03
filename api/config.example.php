<?php
// Copy to config.php and fill in. config.php is not in git.
return [
    'db' => [
        'host' => 'localhost',
        'port' => 3306,
        'name' => 'beds2bytes',
        'user' => 'db_user',
        'password' => 'db_password',
    ],

    // Local testing without SSO only. Keep 'enabled' => false on the server.
    // When REMOTE_USER is missing, the user comes from the X-Dev-User header,
    // the b2b_dev_user cookie, or 'user' below.
    'dev' => [
        'enabled' => false,
        'user' => 'teacher1',   // put this username in admins.php to test as a teacher
    ],
];
