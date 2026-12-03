# Beds2Bytes Backend

Backend for **Beds2Bytes**, a virtual hospital ward where nursing, physiotherapy and
occupational therapy students practise on simulated patient cases. Teachers create
patient **cases** (vital signs, diagnosis, medication, lab samples, learning goals) and
run **simulations** of them. Students join a simulation and follow the patient on a
live dashboard, while the teacher changes vital signs in real time.

This service provides:

- **REST API**: users, cases, simulations and simulation images (FastAPI)
- **WebSocket** (`/ws`): live sync of vital signs and journals inside a simulation
- **Authentication**: JWT tokens, roles `student` / `teacher` / `admin`
- **Image storage**: images uploaded to a simulation, served from `/images`

Related repositories: `frontend` (static web UI that uses this API) and `websocket`
(an older standalone websocket prototype that is no longer used, see its README).

## Contents

- [Tech stack](#tech-stack)
- [Quick start (local)](#quick-start-local)
- [Quick start (Docker)](#quick-start-docker)
- [Configuration](#configuration)
- [Users and roles](#users-and-roles)
- [API reference](#api-reference)
- [WebSocket protocol](#websocket-protocol)
- [Database schema](#database-schema)
- [Images](#images)
- [Hosting](#hosting)
- [Project structure](#project-structure)
- [Known limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)

## Tech stack

| | |
|---|---|
| Language | Python 3.11 |
| Framework | FastAPI, served by uvicorn |
| Database | MariaDB 10.11+ via SQLAlchemy and the `pymysql` driver |
| Auth | JWT (`python-jose`, HS256), passwords hashed with Argon2 (`passlib`) |

See `requirements.txt` for all dependencies.

## Quick start (local)

Requirements: Python 3.11 and a running MariaDB server.

1. **Create the database and a user** (as a MariaDB admin):

   ```sql
   CREATE DATABASE beds2bytes CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'db_user'@'%' IDENTIFIED BY 'db_password';
   GRANT ALL ON beds2bytes.* TO 'db_user'@'%';
   ```

2. **Install the dependencies** in a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configure**: copy `.env_example` to `.env` and fill it in (see [Configuration](#configuration)).

4. **Run** from the repository root (not from inside `app/`):

   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

   The tables are created automatically on the first start.

5. **Create the first admin.** Registration only creates students, so bootstrap an admin:

   ```bash
   python -m app.create_admin --email admin@example.com --username admin
   ```

   The script asks for a password. If the email already exists, that user is promoted to admin instead.

6. Open the API docs at <http://localhost:8000/docs>. To use the UI, start the `frontend`
   (see its README).

## Quick start (Docker)

```bash
cp .env_example .env     # then edit the values
docker compose up --build
```

This starts two containers:

- `fastapi-app`: the backend on <http://localhost:8080>. `./app` is mounted into the container, so code changes reload when `MODE=development`.
- `mariadb`: MariaDB 10.11. The database, user and password come from `DBNAME`, `DBUSER` and `DBPW` in `.env`; data is kept in the `mariadb-data` volume. `DBURL` is set to `mariadb:3306` automatically.

Create the first admin inside the container:

```bash
docker compose exec fastapi-app python -m app.create_admin --email admin@example.com --username admin
```

## Configuration

All settings are read from environment variables or a `.env` file in the repository root.

| Variable | Example | Description |
|---|---|---|
| `MODE` | `development` | `development` auto-reloads on code changes (Docker only). `production` disables it |
| `DBNAME` | `beds2bytes` | Database name |
| `DBUSER` | `db_user` | Database user |
| `DBPW` | `db_password` | Database password |
| `DBURL` | `127.0.0.1:3306` | `host:port` of MariaDB |
| `SECRETKEY` | long random string | Signs the JWT tokens. Keep it secret. Changing it logs everyone out |

The app refuses to start if any database setting is missing. A good secret key can be made with
`python -c "import secrets; print(secrets.token_hex(32))"`.

## Users and roles

| Role | Can do |
|---|---|
| `student` | Read cases. Join a simulation **once with its passphrase**, then open its dashboard, images and live room. In the live room only journal updates are accepted; the vital sign gauges are teacher-controlled |
| `teacher` / `admin` | Same rights for both: create, edit and delete cases and simulations, upload and delete images, list users, change roles. No passphrase needed |

- `POST /users/` (registration) **always creates a student**, whatever role is sent.
- A teacher or admin changes a role with `PATCH /users/{user_id}/role`.
- Roles are checked against the database on every request, so a role change applies without logging in again.
- Login tokens are valid for **120 minutes**.

## API reference

All endpoints except registration and login need the header
`Authorization: Bearer <access_token>`. Interactive docs with request and response
examples: `/docs` (Swagger) or `/redoc`.

**Who:** *any* = any logged-in user, *joined* = teachers/admins, or students who joined the simulation, *staff* = teachers and admins.

### Users `/users`

| Method | Path | Who | Description |
|---|---|---|---|
| POST | `/users/` | public | Register (`username`, `email`, `password`). Always creates a student |
| POST | `/users/login` | public | Log in with `email` + `password`. Returns `access_token`, `expires_in` and user info |
| GET | `/users/me` | any | The logged-in user |
| PATCH | `/users/` | any | Update your own `username`, `email` or `password` |
| DELETE | `/users/` | any | Delete your own account, with your cases, simulations and files |
| GET | `/users/all` | staff | List all users |
| PATCH | `/users/{user_id}/role` | staff | Set a user's role (`student`, `teacher`, `admin`) |

### Cases `/cases`

| Method | Path | Who | Description |
|---|---|---|---|
| GET | `/cases/` | any | All cases (404 if there are none) |
| GET | `/cases/{case_id}` | any | One case |
| POST | `/cases/` | staff | Create a case |
| PATCH | `/cases/{case_id}` | staff | Update the fields sent. `base_values` is merged into the existing values, not replaced |
| DELETE | `/cases/{case_id}` | staff | Delete a case. **409** if simulations still use it |

Example case body:

```json
{
  "case_name": "Atrial fibrillation",
  "patient_name": "Test Patient",
  "patient_id": "P-001",
  "base_values": {"hr": 118, "spo2": 95, "nibp_high": 132, "nibp_low": 84, "gluc": 6.1, "bt": 37.1},
  "base_problem": "New-onset atrial fibrillation",
  "learning_goals": "Recognise irregular rhythm on ECG",
  "start_point": "Admitted from ER with palpitations",
  "ai_summary": "Patient summary text shown on the dashboard",
  "medication_list": "...",
  "lab_samples": "..."
}
```

The dashboard reads these `base_values` keys: `hr` (heart rate), `spo2`, `nibp_high` and `nibp_low` (blood pressure), `gluc` (glucose) and `bt` (body temperature).

### Simulations `/simulations`

| Method | Path | Who | Description |
|---|---|---|---|
| GET | `/simulations/` | any | Active simulations, each with its case and a `joined` flag for the caller |
| GET | `/simulations/user` | any | Simulations created by the caller |
| GET | `/simulations/{sim_id}` | joined | One simulation with its case. `passphrase` is only included for staff |
| POST | `/simulations/{sim_id}/join` | any | Join with `{"passphrase": "..."}`. Wrong passphrase gives **403**. Only needed once per student |
| POST | `/simulations/` | staff | Create (`case_id`, `name`, optional `passphrase`, default `beds2bytes`). 404 if the case doesn't exist |
| PATCH | `/simulations/{sim_id}` | staff | Update the fields sent, e.g. `{"state": false}` to deactivate |
| DELETE | `/simulations/{sim_id}` | staff | Delete it, together with its participants and uploaded images |

### Images `/rooms`

The room ID is the simulation ID.

| Method | Path | Who | Description |
|---|---|---|---|
| GET | `/rooms/{sim_id}/images` | joined | URLs of the simulation's images |
| POST | `/rooms/{sim_id}/images` | staff | Upload one image (multipart field `file`): png, jpg, gif or webp |
| DELETE | `/rooms/{sim_id}/images` | staff | Delete all images of the simulation |

## WebSocket protocol

Connect to:

```
ws://<host>/ws?token=<access_token>&room=<sim_id>      (wss:// behind HTTPS)
```

The connection is closed (policy violation, code 1008) if the token is invalid, the
simulation doesn't exist, or a student hasn't joined it.

**Sending.** The frontend sends:

```json
{"type": "update", "payload": {"id": "hr-value", "message": "120", "role": "nurse_notes"}}
```

- `payload.id`: what changed, either a gauge (`hr-value`, `spo2-value`, `nibp-value-high`, `nibp-value-low`, `glucose-value`, `temp-value`) or `journal`.
- `message`: the new value or journal text.
- `role`: the journal the user is writing in: `nurse_notes`, `phys_notes` or `ergo_notes`.

**Receiving.** Every message is forwarded to **all other** users in the same room, wrapped like this:

```json
{"type": "update", "from": "<user id>", "room": "<sim_id>", "payload": { ... }}
```

**Rules:**

- **Student messages:** only messages with `payload.id == "journal"` are forwarded. Gauge changes from students are dropped.
- **Nothing is stored.** Someone who joins later doesn't receive the current values; they start from the case's `base_values`. Every run starts fresh on purpose.
- **Rooms live in memory** in the backend process, so run a single backend instance, or users on different instances won't see each other.

## Database schema

The models are in `app/database/`. On startup `Base.metadata.create_all` creates
**missing tables only**; it never alters existing ones. There is no migration tool yet,
so after changing a model either alter the table by hand or recreate the database.

Every table has `id` as primary key and `created_at` / `updated_at` timestamps.

| Table | Columns | Relations |
|---|---|---|
| `users` | `username` (unique), `email` (unique), `password` (Argon2 hash), `role` | Owns cases, simulations and files; they are deleted with the user |
| `cases` | `case_name`, `patient_name`, `patient_id`, `base_values` (JSON), `base_problem`, `learning_goals`, `start_point`, `ai_summary`, `medication_list`, `lab_samples` | One case has many simulations. A case in use can't be deleted |
| `simulations` | `name`, `case_id`, `nurse_notes`, `ergo_notes`, `phys_notes`, `passphrase`, `state` (active) | Belongs to a case and its creator |
| `simulation_participants` | `simulation_id`, `user_id` (unique pair) | Students who joined; deleted with the simulation or user |
| `files` | `simulation_id`, `file_name`, `file_path` | Defined but not used yet: uploads are only stored on disk |

## Images

Uploads are saved to `app/uploads/<sim_id>/<uuid>.<ext>` and served without
authentication at `/images/<sim_id>/<file>`. The random file names make the URLs
hard to guess.

**This folder must be on persistent storage when hosted**, or images are lost when
the container is restarted or redeployed. It is git-ignored.

## Hosting

- **Port:** the container serves plain HTTP on port **8080**. HTTPS and certificates are handled by the hosting provider (reverse proxy or load balancer), which also has to allow WebSocket upgrades on `/ws`.
- **Proxy headers:** in production uvicorn trusts `X-Forwarded-*` headers, so image URLs come out as `https://`.
- **Settings:** set `MODE=production` and all variables from [Configuration](#configuration).
- **Storage:** give `/code/app/uploads` a persistent volume.
- **Instances:** run **one** instance (see the WebSocket notes above).
- **CORS:** allows all origins.

## Project structure

```
backend/
├── Dockerfile                 # Image: Python 3.11 + uvicorn on port 8080
├── docker-compose.yml         # Local dev: backend + MariaDB
├── requirements.txt
├── .env_example               # Copy to .env
└── app/
    ├── main.py                # App setup, routers, CORS, /images static files, table creation
    ├── config.py              # Upload folder
    ├── constants.py           # RoleEnum
    ├── create_admin.py        # CLI: create or promote an admin
    ├── routers/
    │   ├── users.py           # /users
    │   ├── cases.py           # /cases
    │   ├── simulation.py      # /simulations (incl. join)
    │   └── files.py           # /rooms/{id}/images
    ├── security/
    │   ├── create_token.py    # Issues JWTs (120 min)
    │   ├── verify.py          # Validates JWTs on HTTP requests
    │   └── roles.py           # Staff and simulation access checks
    ├── database/
    │   ├── database.py        # Engine and session (MariaDB)
    │   ├── mixins.py          # created_at / updated_at
    │   └── *_database.py      # One model per table
    └── websocket/
        ├── websocket.py       # /ws rooms and broadcasting
        └── auth.py            # JWT check for the websocket
```

## Known limitations

- **Runs aren't recorded.** Each run of a simulation starts fresh from the case's `base_values` and empty journals. This is intended, because the same simulation is reused for several student groups. Journals and vital sign changes are only shared live. A per-run log (simulation + student group) is a possible future feature. The `nurse_notes`, `phys_notes` and `ergo_notes` columns aren't used by the dashboard.
- **No migrations.** Schema changes on an existing database must be applied by hand.
- **Loose passphrases.** The passphrase is stored in plain text and may be empty. Joining is permanent: changing the passphrase doesn't remove students who already joined.
- **No ownership.** Every teacher can edit every case and simulation (intended: teachers have admin rights).

## Troubleshooting

| Problem | Cause / fix |
|---|---|
| `RuntimeError: Missing database settings` | `.env` is missing or incomplete, or the app was not started from the repository root |
| `ImportError: attempted relative import` | Start with `uvicorn app.main:app` from the repository root, not `fastapi dev app/main.py` or from inside `app/` |
| `Can't connect to MySQL server` | MariaDB isn't running or `DBURL` is wrong (in Docker it is `mariadb:3306`) |
| A new column doesn't appear | `create_all` doesn't alter tables; alter the table by hand or recreate the database |
| Login works but every request gives 401 | The token has expired (120 min) or `SECRETKEY` changed; log in again |
| A student gets 403 on a simulation | They haven't joined it with the passphrase yet |
