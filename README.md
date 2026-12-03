# Beds2Bytes (Virtual Ward) v2

A virtual hospital ward where nursing, physiotherapy and occupational therapy students
practise on simulated patients. Teachers create patient **cases** and run **simulations**
of them; students follow the patient on a live dashboard (vital signs, ECG, patient
information, lab results, images) and write a journal for their profession, while the
teacher changes the vital signs in real time.

**Using the app?** See the [User Manual](USER_MANUAL.md).

v2 is a rewrite of the Python/FastAPI + WebSocket version for a plain **PHP + MariaDB**
host behind **SSO**: no Python, no WebSockets, no Composer, no build step.

## Contents

- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Local development](#local-development)
- [Deployment](#deployment)
- [Configuration](#configuration)
- [Users and roles](#users-and-roles)
- [API reference](#api-reference)
- [Live sync](#live-sync)
- [Database](#database)
- [Known limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)

## How it works

| | |
|---|---|
| Frontend | Static HTML, CSS and JavaScript (no framework, no build). ECG drawn with [Smoothie Charts](http://smoothiecharts.org/) |
| Backend | Plain PHP 8.4 with PDO, one entry point `api/index.php` |
| Database | MariaDB 10.11+ |
| Login | SSO in front of the whole site. Apache passes the username as `REMOTE_USER`; the app has no login of its own |
| Live updates | The dashboard polls the API every 5 s (the host has no WebSockets) |

Production: `https://cgi.arcada.fi/~bistromd/b2b/`, API under `.../b2b/api/`.

## Project structure

```
v2/
├── index.html                 Redirects to simulations/
├── common.js                  API address (derived from where this file is served), api() helper, escapeHtml()
├── simulations/               Simulation list, join with passphrase, case and simulation management
├── dashboard/                 Patient dashboard (?id=<simulation id>)
│   ├── main.js                Gauges, popups, images, ECG
│   ├── sync.js                Polling, journal locks and saving, new runs
│   └── smoothie.js            ECG chart library
├── api/
│   ├── index.php              Routing, JSON responses, error handling
│   ├── .htaccess              Rewrite to index.php, deny config files
│   ├── config.example.php     Copy to config.php (not in git)
│   ├── admins.example.php     Copy to admins.php (not in git): teacher/admin SSO usernames
│   ├── lib/                   http, db, auth, cases, simulations, images, sync (denied to browsers)
│   └── uploads/               Uploaded images per simulation (not in git); .htaccess allows images only
├── sql/
│   ├── schema.sql             Tables
│   └── seed.sql               Demo case (atrial fibrillation) + simulation, owned by a 'demo' user
├── dev/                       Local development only, don't upload
│   ├── router.php             Router for PHP's built-in server (stands in for Apache + .htaccess)
│   ├── smoke_test.py          API test, every endpoint as a teacher and two students
│   └── e2e_test.py            Browser test, teacher + student (Playwright)
├── plan.md                    Porting plan and decisions
└── USER_MANUAL.md
```

## Local development

Requirements: PHP 8.4 with `pdo_mysql` and `fileinfo`, and a MariaDB server.

1. Create a database and user, then load the tables and demo data:

   ```bash
   mariadb -u root -e "CREATE DATABASE b2b_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
     CREATE USER 'b2b_v2'@'localhost' IDENTIFIED BY 'b2b_v2_dev';
     GRANT ALL ON b2b_v2.* TO 'b2b_v2'@'localhost';"
   mariadb -u root b2b_v2 < sql/schema.sql
   mariadb -u root b2b_v2 < sql/seed.sql
   ```

2. Copy `api/config.example.php` to `api/config.php`, fill in the database settings and set
   `'dev' => ['enabled' => true, 'user' => '<your username>']`. Copy `api/admins.example.php`
   to `api/admins.php` and put that username in it, so the default dev user is a teacher.

3. Start the server from the folder above `v2/`:

   ```bash
   PHP_CLI_SERVER_WORKERS=4 php -S 0.0.0.0:3000 -t v2 v2/dev/router.php
   ```

   `PHP_CLI_SERVER_WORKERS` matters: without it the built-in server answers one request
   at a time and several polling dashboards queue behind each other.

4. Open <http://localhost:3000/>. The router serves the app under `/~bistromd/b2b/`, like
   production. You are the dev user from `config.php`.

**Testing as several people.** Without SSO, the API takes the user from (in order) the
`X-Dev-User` header, the `b2b_dev_user` cookie, or `dev.user` in `config.php`. In a
browser, open `/~bistromd/b2b/dev-user?as=student1` to set the cookie (use a private
window so the two windows are different people); `dev-user?as=` resets it. Students join
the demo simulation with the passphrase `beds2bytes`.

**Tests** (with the server running):

```bash
python3 v2/dev/smoke_test.py      # API: ~90 checks, waits ~30 s for lock expiry
python3 v2/dev/e2e_test.py        # Browser: needs `pip install playwright && playwright install chromium`
```

Both act as the default dev user for the teacher, so that user must be in `api/admins.php`.
They create their own student users (`smoke_student*`, `e2e_*`), which stay in the users table.

## Deployment

The app is uploaded as files; there is nothing to build or install.

1. **Database.** In an empty database, import `sql/schema.sql`, then `sql/seed.sql` if you
   want the demo case. `schema.sql` only creates tables and fails if they already exist.

2. **Upload** to `~bistromd/public_html/b2b/` (or wherever `/~bistromd/b2b/` points):
   `index.html`, `common.js`, `simulations/`, `dashboard/`, `api/` (including the
   `.htaccess` files). **Don't upload** `dev/`, `sql/`, `plan.md`, or a local `api/config.php`
   (`api/admins.php` can be the same as locally, if it lists the same teachers).

3. **`api/config.php`**: copy `config.example.php`, fill in the database settings and
   keep `'dev' => ['enabled' => false]`.

4. **`api/admins.php`**: copy `admins.example.php` and list the SSO usernames of teachers/admins.

5. **`api/.htaccess`**: `RewriteBase` must be the URL path of the `api/` folder,
   `/~bistromd/b2b/api/`. Change it if the app moves.

6. **Uploads folder**: `api/uploads/` must be writable by the user PHP runs as
   (`chmod 755` if PHP runs as you, otherwise `775`/`777`).

7. **SSO** must cover `/~bistromd/b2b/` including `api/`, or the API answers 401 "Not logged in".

### Checks after deploying

| Open / do | Expected |
|---|---|
| `…/b2b/api/users/me` | JSON with your username and `"role": "staff"` |
| `…/b2b/api/config.php`, `…/b2b/api/admins.php`, `…/b2b/api/lib/db.php` | 403 Forbidden |
| `…/b2b/` | Redirects to the simulation list |
| Dashboard → Pictures → upload an image, then open it | The image shows |
| A teacher and a student on the same simulation | Vital signs and journal sync within ~5 s; the journal lock works (see the User Manual) |
| Let the SSO session expire (or delete its cookie), then click something on the dashboard | The page reloads through the SSO login |

If a folder answers **500 Internal Server Error** right after uploading, the host doesn't
allow one of the `.htaccess` directives (`AllowOverride`). Check the Apache error log; the
usual suspect is `Options` in `api/uploads/.htaccess` or `api/.htaccess`; remove that line.

## Configuration

`api/config.php` (not in git; template `config.example.php`):

| Key | Description |
|---|---|
| `db.host`, `db.port`, `db.name`, `db.user`, `db.password` | MariaDB connection |
| `dev.enabled` | Local testing without SSO. **Must be `false` on the server.** Even when on, it is ignored whenever `REMOTE_USER` is set |
| `dev.user` | Default user when `dev.enabled` and no header/cookie is given |

`api/admins.php` (not in git; template `admins.example.php`) returns the list of staff
usernames. Fixed values in the code:

| Value | Where | |
|---|---|---|
| Poll interval 5 s, journal save delay 2 s | `dashboard/sync.js` | `POLL_MS`, `SAVE_DELAY_MS` |
| Journal lock expiry 15 s | `api/lib/sync.php` | `LOCK_SECONDS` |
| Journal templates | `dashboard/sync.js` | `JOURNAL_TEMPLATES` |
| Reference material links | `dashboard/main.js` | `MATERIAL_LINKS` |

## Users and roles

- The user is `$_SERVER['REMOTE_USER']` (or `REDIRECT_REMOTE_USER`, which Apache uses after
  the rewrite to `index.php`), lower-cased. A `users` row is created on the first request.
- **Staff** (teachers and admins, same rights) are the usernames in `api/admins.php`;
  everyone else is a **student**. A change in the file applies on the next request.
- Students join each simulation once with its passphrase. This keeps parallel classes out
  of each other's simulations.

| | Student | Staff |
|---|---|---|
| Open a simulation | After joining with the passphrase | Directly |
| Create, edit, delete cases and simulations | – | ✓ |
| Change vital signs, start a new run | – | ✓ |
| Write journals | ✓ | ✓ |
| View images / upload and delete images | ✓ / – | ✓ / ✓ |

## API reference

Base: `…/b2b/api/`. JSON in and out; errors are `{"detail": "..."}` (some 409s add fields).
Status codes: 401 not logged in, 403 not allowed / not joined / wrong passphrase,
404 not found, 409 conflict, 413 file too large, 422 invalid input.

**Who:** *any* = any logged-in user, *joined* = staff, or students who joined the simulation.

| Method | Path | Who | |
|---|---|---|---|
| GET | `users/me` | any | `{id, username, role: "staff"\|"student", is_staff}` |
| GET | `cases` | any | All cases (array) |
| POST | `cases` | staff | Create. All text fields required (may be empty, except `case_name`); `base_values` optional |
| GET | `cases/{id}` | any | One case |
| PATCH | `cases/{id}` | staff | Fields sent only; `base_values` is merged, `null` removes a value |
| DELETE | `cases/{id}` | staff | 409 while simulations use it |
| GET | `simulations` | any | Active simulations, each with `case` and `joined` |
| GET | `simulations/user` | any | Simulations created by the caller |
| POST | `simulations` | staff | `{case_id, name, passphrase?, state?}`; passphrase defaults to `beds2bytes` |
| GET | `simulations/{id}` | joined | With its `case`; `passphrase` only for staff |
| PATCH | `simulations/{id}` | staff | `name`, `passphrase`, `state`, `case_id` |
| DELETE | `simulations/{id}` | staff | With participants, run state and images |
| POST | `simulations/{id}/join` | any | `{passphrase}`; 403 if wrong. Once per student |
| GET | `simulations/{id}/state?since=N&run=R&holding=J` | joined | See [Live sync](#live-sync) |
| POST | `simulations/{id}/state` | joined | `{key, value, run?, release?}` |
| POST | `simulations/{id}/lock` | joined | `{journal, action: "acquire"\|"release", run?}` |
| POST | `simulations/{id}/reset` | staff | Start a new run |
| GET | `rooms/{id}/images` | joined | `{room_id, images: [url, …]}` |
| POST | `rooms/{id}/images` | staff | Multipart field `file`: png, jpg, gif, webp (checked on content) |
| DELETE | `rooms/{id}/images` | staff | All images of the simulation |

A case: `id, user_id, case_name, patient_name, patient_id, base_values, base_problem,
learning_goals, start_point, ai_summary, medication_list, lab_samples, created_at, updated_at`.
`base_values` keys: `hr`, `spo2`, `nibp_high`, `nibp_low`, `gluc`, `bt`.

## Live sync

The state of a run is stored in `sim_state`: one row per vital sign
(`hr-value`, `spo2-value`, `nibp-value-high`, `nibp-value-low`, `glucose-value`, `temp-value`)
and per journal (`journal:nurse_notes`, `journal:phys_notes`, `journal:ergo_notes`).
Every change takes the next `simulations.sync_version`.

**Polling.** `GET state?since=N&run=R` returns
`{run, full, version, changes: [{key, value, version, updated_by}], locks: {journal: {user, mine, expires_in}}}`.
If `R` isn't the current run (or is missing), `full` is true and `changes` holds the whole
state; the client starts from the case's `base_values` and the journal templates and applies
the changes on top. Otherwise `changes` has everything after version `N`. The client sends the
returned `version` as `since` next time.

**Saving.** `POST state {key, value, run}`. Vital signs: staff only, numbers. Journals: allowed
if the caller holds the journal's lock or nobody does (saving takes/renews the lock);
409 with `locked_by` if someone else holds it. A `run` that isn't current gives 409 with the new `run`.

**Journal locks.** One editor per journal. `lock acquire` returns the journal's current `value`
(or 409 with `locked_by`). A lock lasts 15 s and is renewed by the editor's polls
(`holding=<journal>`) and saves. The client releases it when the textarea loses focus, and on
closing the page saves and releases in one request (`release: true`). A student who drops out
frees the journal after at most 15 s.

**New run.** `POST reset` deletes the run's state and increases `simulations.run`; every client
gets the full state on its next poll. Until then the run is kept, so a student who reconnects
sees the run as it is.

## Database

`sql/schema.sql`. All tables have `id`, `created_at` and `updated_at`
(`ON UPDATE CURRENT_TIMESTAMP`); times are UTC.

| Table | Columns | Notes |
|---|---|---|
| `users` | `username` | Created on first request |
| `cases` | `user_id`, `case_name`, `patient_name`, `patient_id`, `base_values` (JSON), `base_problem`, `learning_goals`, `start_point`, `ai_summary`, `medication_list`, `lab_samples` | Can't be deleted while a simulation uses it |
| `simulations` | `user_id`, `case_id`, `name`, `passphrase`, `state` (active), `run`, `sync_version` | |
| `simulation_participants` | `simulation_id`, `user_id` | Students who joined; deleted with the simulation |
| `sim_state` | `simulation_id`, `state_key`, `value`, `version`, `updated_by`, `lock_user_id`, `lock_until` | Current run; cleared by a new run |

There are no migrations: change the schema by hand with `ALTER TABLE` and update `schema.sql`.

## Known limitations

- **Runs aren't logged.** A new run clears the previous one. A per-run log (simulation + student group) is a possible future feature.
- **No lock icon yet.** The journal status line says who is editing; a pen icon is planned.
- **Inactive simulations** (`state: false`, via the API) disappear from the list and have no UI to reactivate them.
- **Passphrases** are stored in plain text; joining is permanent, also after the passphrase changes.
- **No ownership.** Every teacher can edit every case and simulation (intended).
- **Delay.** Changes reach others within about 5 s (the poll interval).

## Troubleshooting

| Problem | Cause / fix |
|---|---|
| `{"detail": "Not logged in"}` | SSO doesn't cover `api/`, or (locally) `dev.enabled` is false |
| `{"detail": "api/config.php is missing…"}` | Create it from `config.example.php` (same for `admins.php`) |
| `{"detail": "Internal server error"}` | Details are in the PHP error log (prefix `Beds2Bytes API:`); often wrong database settings |
| Every API URL gives 404 from Apache | Rewrite not active: check `RewriteBase` in `api/.htaccess` and that `.htaccess` files are allowed |
| 500 on a whole folder | A `.htaccess` directive isn't allowed on the host, see [Deployment](#deployment) |
| A teacher sees no teacher buttons | Their SSO username isn't in `api/admins.php` (check spelling; compared lower-case) |
| Images upload but don't show | `api/uploads/` permissions, or `api/uploads/.htaccess` blocked by the host |
| Image upload says "too large" | PHP's `upload_max_filesize` / `post_max_size` |
| Dashboards update slowly locally | Start the built-in server with `PHP_CLI_SERVER_WORKERS=4` |
