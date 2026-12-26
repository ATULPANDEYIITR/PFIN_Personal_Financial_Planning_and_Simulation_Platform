# PFIN Identity and Investigation Case Management

## Overview

PFIN 1.2.0 adds an authenticated application service alongside the existing local financial-planning engines. FastAPI serves the static browser application and the `/api/v1` endpoints from the same origin. PostgreSQL persists named accounts, sessions, investigation cases and audit events.

The financial projections do not move to the server. Monte Carlo calculations, goal benchmarks, return scenarios and retirement simulations still execute in the browser or in the Python CLI. The PostgreSQL service is used for identity and investigation case records.

## Roles and permissions

| Capability | Administrator | Investigator | Viewer |
|---|---:|---:|---:|
| Sign in with a named account | Yes | Yes | Yes |
| View every case | Yes | No | Yes |
| View cases created by or assigned to the user | Yes | Yes | Yes |
| Create a case | Yes | Yes | No |
| Update an authorized case | Yes | Yes | No |
| Assign/reassign a case | Yes | New cases default to self | No |
| Read case audit history | Yes | For accessible cases | Yes |
| Create named users | Yes | No | No |
| Change user role/activation | Yes | No | No |
| Reset temporary password | Yes | No | No |

Authorization is checked by the API for every request. Investigators can see cases they created or that are assigned to them. Viewers can read case records but cannot mutate them. Administrators can manage accounts and the full case register.

## Authentication design

1. An administrator creates the initial account using the interactive bootstrap command.
2. Administrators provision named investigator/viewer accounts and issue a temporary password.
3. The user signs in with their email and password.
4. The service verifies the Argon2 password hash and creates a random opaque session.
5. The raw session value is delivered in an HttpOnly SameSite=Strict cookie; only its SHA-256 digest is stored in PostgreSQL.
6. A separate session-bound CSRF token is kept in a readable cookie and must be echoed in the `X-CSRF-Token` request header on mutations.
7. Temporary-password accounts must change their password before accessing cases.
8. Logout revokes the server-side session. Disabling an account or changing its role revokes all sessions for that account.

No account is created from the public login screen. There is no self-registration flow.

## Database schema

### `users`

Stores UUID, normalized unique email, display name, Argon2 password hash, role, active state, temporary-password flag and timestamps. A database check constraint limits roles to `admin`, `investigator` and `viewer`.

### `user_sessions`

Stores the user foreign key, unique token digest, CSRF-token digest, expiry and session timestamps. Expired sessions are rejected. Expired rows are cleaned up as users sign in; operators should include periodic cleanup in database maintenance for long-running deployments.

### `investigation_cases`

Stores UUID, generated case number, title, summary, description, status, priority, assigned user, creator, last updater, version and lifecycle timestamps. Database constraints validate the supported status and priority values. Indexes support status/updated ordering, assignment and creator queries.

### `audit_events`

Stores actor, action, resource type, resource ID, JSON details and timestamp. Case events record the action and changed field names. Audit events are application-managed; they are not an immutable or cryptographically chained record.

## HTTP API

The interactive OpenAPI reference is served at `/api/docs`.

### Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login` | Sign in |
| GET | `/api/v1/auth/me` | Read current account |
| POST | `/api/v1/auth/logout` | Revoke current session |
| POST | `/api/v1/auth/password` | Change temporary/current password |

### User administration

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/users` | List users (administrator) |
| POST | `/api/v1/users` | Create named user (administrator) |
| PATCH | `/api/v1/users/{user_id}` | Change display name, role or active state |
| POST | `/api/v1/users/{user_id}/reset-password` | Issue a new temporary password |

### Investigation cases

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/cases` | Filtered, paginated case list |
| POST | `/api/v1/cases` | Create a case |
| GET | `/api/v1/cases/{case_id}` | Read an authorized case |
| PATCH | `/api/v1/cases/{case_id}` | Update an authorized case |
| GET | `/api/v1/cases/{case_id}/events` | Read case activity |

The list endpoint supports `q`, `status`, `priority`, `assigned_to`, `page`, `page_size`, `sort_by` and `sort_order`. Page size is capped at 100. Sortable fields are restricted to a fixed allowlist.

### Operations

- `GET /health/live` checks whether the API process is responding.
- `GET /health/ready` runs a database readiness query and returns HTTP 503 if PostgreSQL is unavailable.

## Local deployment with Docker Compose

### 1. Prepare the environment

From the repository root:

```bash
cp .env.example .env
openssl rand -hex 32
```

Replace the sample `POSTGRES_PASSWORD` in `.env` with the generated value. The sample configuration binds the API to `127.0.0.1:8000` and sets `PFIN_COOKIE_SECURE=false` for localhost HTTP only.

### 2. Start the database and API

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f api
```

The API container waits for the PostgreSQL health check, runs `alembic upgrade head`, then starts Uvicorn.

### 3. Bootstrap the first administrator

```bash
docker compose exec api python -m pfin_server.bootstrap --email admin@example.com --name "PFIN Administrator"
```

The command prompts for the password twice; it does not accept the password as a command-line argument. It refuses to run after an account already exists.

### 4. Sign in and provision accounts

Open `http://localhost:8000`. Sign in with the bootstrap administrator. Use the **Investigation cases** page to create investigators/viewers and manage role/activation. Temporary passwords must be changed by each account at its first sign-in.

### 5. Stop and restart

```bash
docker compose down
docker compose up -d
```

The named PostgreSQL volume is retained by `docker compose down`. Do not use `docker compose down -v` unless you intentionally want to delete the local database volume.

## Migrations

Apply all migrations:

```bash
alembic upgrade head
```

Inspect current migration:

```bash
alembic current
```

The initial schema revision is `20261226_01`. Back up the database before any production migration. Downgrading to base drops the identity, sessions, cases and audit tables and therefore destroys those records.

## Tests

Install the service dependencies:

```bash
python -m pip install -r requirements-server.txt
```

Run the SQLite-backed API authorization tests:

```bash
python -m unittest tests.test_server_api -v
```

Run the full Python suite:

```bash
python -m unittest discover -s tests -v
```

The PostgreSQL integration test is enabled when `PFIN_DATABASE_URL` is set. GitHub Actions provisions PostgreSQL 18, applies the migration and executes that integration check. Browser tests continue to run with Node's built-in test runner.

## Backup and recovery

Create a logical backup:

```bash
docker compose exec -T db pg_dump -U pfin -d pfin > pfin-backup.sql
```

Restore into an existing empty database after confirming the target:

```bash
cat pfin-backup.sql | docker compose exec -T db psql -U pfin -d pfin
```

Store backups outside the repository in encrypted storage, restrict access, retain them according to organizational policy and test recovery regularly.

## Production readiness boundaries

The Compose file is a local deployment baseline, not a complete production platform. Before production use:

- Deploy behind HTTPS and set `PFIN_COOKIE_SECURE=true`.
- Add gateway/reverse-proxy rate limiting for sign-in and sensitive endpoints.
- Restrict database networking and use a secret manager for connection credentials.
- Enable encrypted database storage and encrypted backups.
- Define data classification, case retention, deletion and incident-response procedures.
- Validate the role model with the case owners and administrators.
- Test restore procedures and operational monitoring.
- Perform independent security testing before placing highly sensitive or regulated case content into the system.

PFIN does not currently implement MFA, password recovery, case attachments, field-level encryption, built-in request rate limiting or tamper-proof audit storage. Do not treat the application as certified or compliant with any particular security standard.
