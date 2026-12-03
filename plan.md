# Beds2Bytes v2: port to PHP + MariaDB

Rewrite of the Python/FastAPI + WebSocket app for a PHP-only host behind SSO.
The Python version lives in git history (and a local backup); v2 is a clean rewrite,
no compatibility shims or copies of old code.

## Production host

| | |
|---|---|
| URL | `domain.fi/~bistromd/b2b/` (userdir, not the domain root) |
| Web server | Apache, `.htaccess` allowed |
| PHP | 8.4.28, no Composer (file upload only), Argon2 available |
| Limits | `max_execution_time` 30 s, `memory_limit` 128M, connection timeout 300 s, keep-alive 5 s |
| Database | MariaDB, schema and seed imported by hand |
| Auth | SSO in front of the whole site. `REMOTE_USER` = bare username (no `@domain`) |
| Not available | Python, WebSockets, long-running processes |

Sessions: `REMOTE_USER` is set by Apache's SSO module, so the app does not use PHP
sessions at all. `session.cookie_lifetime=0` (cookie until browser closes),
`gc_maxlifetime=1440` (24 min) and `cache_expire=180` only affect `$_SESSION`, which we
don't use. When the SSO session runs out, API calls get redirected to the SSO login;
the frontend detects a non-JSON response and reloads the page to go through SSO again.

## Layout

```
v2/
├── index.html                      redirects to simulations/
├── common.js                       API_URL from common.js's own location (works under any base path), api() helper
├── simulations/                    list, join (passphrase), case + simulation management
├── dashboard/                      patient dashboard (?id=<sim>), sync.js replaces websocket.js
├── api/
│   ├── index.php                   front controller: routing, JSON, errors
│   ├── .htaccess                   rewrite to index.php (RewriteBase /~bistromd/b2b/api/), deny lib/ + config
│   ├── config.php                  DB settings + dev overrides (not web-readable, not in git)
│   ├── config.example.php          template for config.php
│   ├── admins.php                  staff whitelist (not in git; template admins.example.php)
│   ├── lib/                        db, auth, cases, simulations, images, sync
│   └── uploads/                    images; .htaccess blocks script execution
├── sql/
│   ├── schema.sql
│   └── seed.sql                    AF case + simulation, owned by a 'demo' user
├── dev/router.php                  php built-in server router (no .htaccess there), serves under /~bistromd/b2b/
├── dev/smoke_test.py               API test against the dev server
└── README.md, USER_MANUAL.md
```

Dropped: login/register pages, JWT, `legacy/`, `create_admin.py`, `demo.sql`, Docker files.

## Auth and roles

- User = `$_SERVER['REMOTE_USER']`, falling back to `REDIRECT_REMOTE_USER` (Apache renames
  it after the internal rewrite). Missing → 401.
- Role: username in `admins.php` → staff (teacher/admin, same rights). Everyone else → student.
- A `users` row is created on first request (needed as owner / participant reference).
- Students join each simulation once with its passphrase (kept: stops parallel classes
  opening each other's simulations).
- Dev only (`dev.enabled` in `config.php`, ignored whenever REMOTE_USER is set): the user comes from the `X-Dev-User` header, the `b2b_dev_user` cookie, or a default.

## Database (`sql/schema.sql`)

All tables: `id`, `created_at DEFAULT CURRENT_TIMESTAMP`,
`updated_at DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP`.

| Table | Columns |
|---|---|
| `users` | `username` (unique) |
| `cases` | `user_id`, `case_name`, `patient_name`, `patient_id`, `base_values` (JSON), `base_problem`, `learning_goals`, `start_point`, `ai_summary`, `medication_list`, `lab_samples` |
| `simulations` | `user_id`, `case_id` (RESTRICT: case in use can't be deleted), `name`, `passphrase`, `state` (active), `run`, `sync_version` |
| `simulation_participants` | `simulation_id`, `user_id` (unique pair), cascade delete |
| `sim_state` | `simulation_id`, `state_key` (`hr-value`, …, `journal:nurse_notes`, …), `value`, `version`, `updated_by`, `lock_user_id`, `lock_until`; unique (`simulation_id`, `state_key`) |

Each change takes the next `simulations.sync_version` as its `version`, so a poll can ask
"everything after N". "Start new run" deletes the `sim_state` rows and increases `run`;
a client that sees a different `run` reloads the full state.
Dropped from v1: `users.email/password/role`, `files` table, `simulations.*_notes`.

## API (`/b2b/api/…`)

Same paths, status codes and `{"detail": "..."}` errors as v1 where the endpoint survives.
Response bodies are cleaned up (the frontend is adapted in phase 3): lists are plain arrays
and empty lists are `[]` (v1 gave 404 / a message object, and nested each case in a list);
create and update return the object itself; validation errors are 422 with a text `detail`.

| Method | Path | Who | |
|---|---|---|---|
| GET | `/users/me` | any | `{username, role}` |
| GET/POST | `/cases/` | any / staff | |
| GET/PATCH/DELETE | `/cases/{id}` | any / staff / staff | PATCH merges `base_values`; DELETE 409 if in use |
| GET/POST | `/simulations/` | any / staff | list has `joined` flag |
| GET | `/simulations/user` | any | |
| GET/PATCH/DELETE | `/simulations/{id}` | joined / staff / staff | passphrase only shown to staff |
| POST | `/simulations/{id}/join` | any | 403 on wrong passphrase |
| GET/POST/DELETE | `/rooms/{id}/images` | joined / staff / staff | png, jpg, gif, webp (checked with fileinfo) |
| GET | `/simulations/{id}/state?since=N` | joined | changed values + current journal locks + latest version |
| POST | `/simulations/{id}/state` | joined | `{key, value, run?, release?}`. Vitals: staff only. Journal: must hold lock (or it's free); `release: true` saves and frees it |
| POST | `/simulations/{id}/lock` | joined | `{journal, action: acquire\|release, run?}`; acquire returns the current text; 409 + holder if taken |
| POST | `/simulations/{id}/reset` | staff | start new run: clear `sim_state` |

## Live sync (replaces WebSocket)

- Dashboard load: `GET state?since=0` → full current state on top of the case's `base_values`.
  A student who drops out and comes back sees the run as it is, not an empty simulation.
- Poll every **5 s** with `since=<last version>`.
- Vitals (staff): saved on change.
- Journals: one per profession (nurse / phys / ergo), each with its own lock.
  - Textarea is read-only until clicked. On focus → acquire lock; the user can type at once
    (unless someone is known to be editing). Got it → continue from the text the lock returned.
    Taken → back to read-only, status line says who is editing (pen icon is a later task).
  - Typing → save 2 s after the last keystroke (cloud-save style indicator).
  - While focused, each poll renews the lock. On blur → save + release. Closing the tab →
    one save-and-release request (`keepalive`).
  - Lock expires **15 s** after the last renewal, so a student who drops out frees the
    journal after about 3 missed polls.
  - After that the next editor takes the lock and their save wins.
- "Start new run" button (staff): resets vitals to `base_values` and journals to the
  empty profession templates for everyone.

## Phases

1. **Schema + seed** (done): `schema.sql`, `seed.sql`; load into a local `b2b_v2` database.
2. **API** (done): front controller, auth/whitelist, cases, simulations, images, sync + locks.
   `dev/smoke_test.py` checks every endpoint as a teacher and two students (dev users via
   the `X-Dev-User` header; in a browser the `b2b_dev_user` cookie).
3. **Frontend** (done): copy v1 pages into v2, remove login/JWT, relative `config.js`,
   role from `/users/me`, `sync.js` (poll, debounced save, locks), reset button,
   SSO-expiry reload. Verified with a two-browser Playwright run (teacher + student).
4. **Local end-to-end** (done): from /workspace
   `PHP_CLI_SERVER_WORKERS=4 php -S 0.0.0.0:3000 -t v2 v2/dev/router.php`
   (workers: the built-in server otherwise answers one request at a time), then
   http://localhost:3000/. Default user is `dev.user` from `config.php`; switch a browser (private window)
   with `/~bistromd/b2b/dev-user?as=<name>`, empty `as` resets. Automated:
   `dev/smoke_test.py` (API) and `dev/e2e_test.py` (two browsers, Playwright).
   Manual check: vitals sync, journal lock hand-over, drop-out unlock, new run, images.
5. **Docs + deploy checklist** (done): `README.md` (local setup, deployment steps and
   checks, configuration, API, live sync, database, troubleshooting) and `USER_MANUAL.md`
   (SSO instead of accounts, journal locking, runs and "Start new run").

## Later

- Lock indicator (pen icon showing who is editing).
- Per-run log (simulation + student group).
