# TeamFlow Full-Stack Platform

TeamFlow is a league and team-management application built with Django
REST Framework and React. It provides three role-specific experiences:
a public supporter site, a manager workspace, and a custom administrator
control panel.

The application implements the submitted Assignment 1 SRS through Django
models, database constraints, transactional services, AJAX APIs, and a
React interface. See the
[28-requirement implementation map](docs/SRS_IMPLEMENTATION.md)
for implementation and acceptance evidence.

## What the application does

### Supporters

- Browse and search active clubs without a page reload.
- Inspect complete rosters, five starting slots, manager details,
  and waiting-list information.
- Register, sign in, edit a profile, and maintain authentication using
  HttpOnly cookies.
- Add and remove favourites explicitly.
- View inactive and archived favourites with their actual status
  and removal controls.
- Read published league announcements.
- View Sydney match-day weather from Open-Meteo, with persistent caching
  and stale-data fallback.

### Managers

- Sign in using email, username, or a preserved legacy manager ID.
- Claim an eligible team only while unassigned.
- Withdraw from an appointment before choosing another team.
- Sign players to a team waiting list.
- View and edit own-team player names, positions, jersey numbers and squad status.
- Permanently delete an own-team player after confirmation; returning a
  player to the waitlist remains a separate action that keeps the record.
- Assign eligible players to empty slots among five starting positions.
- Receive conflict feedback without overwriting the existing lineup.
- Return a player to the waiting list without deleting the player or
  changing team ownership.

### League administrators

- Use an independent `/control/login` entry point and role-protected APIs.
- View operational metrics, roster distribution, account roles,
  and recent activity.
- View and edit website accounts and teams.
- Switch existing accounts between Supporter, Manager and Administrator.
  Manager access requires a unique manager ID. Leaving Manager removes the
  appointment while retaining the team and players. Role changes require
  the account to sign in again.
- Assign, atomically replace, or remove manager appointments.
- Manage players and announcements through the limited custom panel.
- Filter and paginate records.
- Export all audit records, filtered results or the current page as CSV, including complete structured details and recorded before/after changes.
- Review append-only audit records for privileged mutations.

Website administrator access can be granted to an existing account through
Edit account, or provisioned through trusted management commands. Public
registration cannot grant administrator access. Developer superuser accounts
remain outside the website panel.

## Architecture

| Layer | Implementation |
| --- | --- |
| Presentation | React 19, React Router, custom CSS, Axios AJAX |
| API/application | Django 5.2, Django REST Framework, domain service layer |
| Persistence | Django ORM, migrations, SQLite for local/demo use |
| Authentication | SimpleJWT in HttpOnly cookies, revocable login sessions, CSRF, role permissions, shared throttling, temporary lockout |
| Interoperability | JSON REST, XML league feed, SOAP XML envelope, Open-Meteo integration |
| Operations | Custom administration interface, audit records, health endpoint, Docker, Nginx, Gunicorn |

Frontend pages load on demand through React lazy imports and a shared
loading boundary. Public club search debounces input, cancels superseded
requests and distinguishes empty results from loading/refresh failures.

The main directories are:

```text
Thu-13-16-Group09/
|-- backend/
|   |-- manage.py                # Django command entry point
|   |-- backend/                 # Settings, root routes, WSGI/ASGI
|   |-- core/                    # Models, services, APIs, XML/SOAP
|   |   |-- views/               # Auth, public, favourite, manager and system APIs
|   |   |-- serializers/         # Business-specific validation and representations
|   |   |-- api/                 # Shared HTTP login/error helpers
|   |   |-- queries.py          # Shared read queries
|   |   |-- services.py         # Manager/roster transaction operations
|   |   |-- audit.py            # Application audit recording
|   |   |-- template_views.py   # Server-rendered service index
|   |   `-- test/                # Core backend tests
|   `-- administration_panel/    # Administrator APIs by resource and tests
|-- frontend/
|   |-- src/pages/public/
|   |-- src/pages/manager/
|   |-- src/pages/admin/
|   `-- e2e/                     # Playwright browser tests
|-- docs/
|-- scripts/
|   |-- run_dev.py               # Combined development launcher
|   `-- run_e2e.py               # Isolated browser-test runner
|-- requirements.txt
`-- docker-compose.yml
```

Further documentation:

- [A3 EC2 deployment with Nginx, uWSGI and systemd](docs/DEPLOYMENT.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [Testing and verification](docs/TESTING.md)
- [Feature migration](docs/FEATURE_MIGRATION.md)
- [SRS implementation](docs/SRS_IMPLEMENTATION.md)

## Dependencies

### Backend

The following direct Python dependencies are pinned in `requirements.txt`.
Install them with `python -m pip install -r requirements.txt` inside the
activated virtual environment.

| Package | Version | Purpose |
| --- | --- | --- |
| asgiref | 3.9.1 | ASGI utilities used by Django |
| certifi | 2026.7.22 | CA certificates for verified HTTPS weather-provider requests |
| Django | 5.2.18 | Web framework, authentication, ORM, migrations and security middleware |
| django-cors-headers | 4.9.0 | Credentialed frontend-origin handling |
| djangorestframework | 3.17.2 | API views, serializers, permissions and throttling |
| djangorestframework-simplejwt | 5.5.1 | JWT access and refresh tokens, rotation and blacklisting |
| gunicorn | 23.0.0 | WSGI server for the optional container setup |
| PyJWT | 2.15.1 | JWT encoding and verification |
| sqlparse | 0.6.0 | SQL parsing used by Django |
| coverage | 7.10.6 | Backend line and branch coverage measurement |

The weather integration uses `certifi` with Python's standard-library
`ssl.create_default_context()` to verify the provider's HTTPS certificate.
Certificate verification remains enabled. Invalid stored snapshots and
incomplete provider responses fall back safely. The homepage shows the
observation time in Sydney time and offers a retry for stale or unavailable
conditions; retries respect the shared cache and failure cooldown.

Other transitive Python dependencies are resolved by pip from these
packages' dependency requirements.

### Frontend

The following tables list all direct dependencies declared in
`frontend/package.json`.

"Declared range" is the version requirement in `package.json`.
"Locked version" is the resolved version in `frontend/package-lock.json`.

Run `npm ci` from the `frontend` directory to install the locked dependency
tree. Transitive dependency versions are also recorded in that lockfile.

Runtime dependencies:

| Package | Declared range | Locked version | Purpose |
| --- | --- | --- | --- |
| axios | ^1.12.2 | 1.20.0 | AJAX requests, cookies, CSRF headers and token refresh |
| react | ^19.1.1 | 19.2.7 | Component-based user interface |
| react-dom | ^19.1.1 | 19.2.7 | React rendering in the browser |
| react-icons | ^5.0.1 | 5.7.0 | Interface icons |
| react-router-dom | ^7.9.1 | 7.18.4 | Public, manager and administrator routing |

Development and verification dependencies:

| Package | Declared range | Locked version | Purpose |
| --- | --- | --- | --- |
| @eslint/js | ^9.35.0 | 9.39.5 | ESLint JavaScript configurations |
| @playwright/test | ^1.61.1 | 1.61.1 | Browser regression tests |
| @types/react | ^19.1.13 | 19.2.17 | React type definitions for development tooling |
| @types/react-dom | ^19.1.9 | 19.2.3 | React DOM type definitions for development tooling |
| @vitejs/plugin-react | ^5.0.2 | 5.2.0 | React integration with Vite |
| eslint | ^9.35.0 | 9.39.5 | JavaScript and JSX static analysis |
| eslint-plugin-react-hooks | ^5.2.0 | 5.2.0 | React Hooks lint rules |
| eslint-plugin-react-refresh | ^0.4.20 | 0.4.26 | React Refresh lint rules |
| globals | ^16.4.0 | 16.5.0 | Environment global definitions for ESLint |
| prettier | 3.9.10 | 3.9.10 | Consistent JavaScript, JSX and CSS source formatting |
| vite | ^7.1.6 | 7.3.6 | Development server and production build |

When dependencies change, update these tables from the dependency
manifests and lockfile rather than from the versions installed on one
developer's machine.

## Local setup

Prerequisites:

- Python 3.11 or newer.
- Node.js 20.19 or newer in the 20.x series, or Node.js 22.12 or newer.
- npm.

Python 3.13.6 was used for the recorded local verification.

Start each command block from the repository root unless another
directory is stated. On macOS/Linux, use `python3` before activating
the virtual environment if required by your installation.

### 1. Configure an optional explicit development secret

Local debug mode has a clearly marked development-only fallback secret.
To override it, generate and export a random value in the terminal
that will run Django.

Windows PowerShell:

```powershell
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Git Bash, macOS, or Linux:

```bash
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
```

Django does not automatically load `.env` or `.env.example` during a
local `manage.py` run. Export local overrides in the Django terminal.

For Docker Compose, copy `.env.example` to `.env`. Only variables
referenced with `${...}` in `docker-compose.yml` are read from that file.
Other container settings are fixed in the Compose configuration.

### 2. Install and start Django

Windows PowerShell:

```powershell
python -m venv venv
./venv/Scripts/Activate.ps1
python -m pip install -r requirements.txt
Set-Location backend
python manage.py migrate
python manage.py seed_demo --reset-passwords
python manage.py runserver 127.0.0.1:8000
```

Windows Git Bash:

```bash
python -m venv venv
source venv/Scripts/activate
python -m pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py seed_demo --reset-passwords
python manage.py runserver 127.0.0.1:8000
```

macOS/Linux:

```bash
python -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py seed_demo --reset-passwords
python manage.py runserver 127.0.0.1:8000
```

Keep this terminal running. Django listens on
`http://127.0.0.1:8000`.

Gunicorn is used by the optional local Docker demo. The A3 EC2 deployment
uses uWSGI; see `docs/DEPLOYMENT.md`. Local Windows development
uses Django's `runserver`.

### 3. Start React in another terminal

From the repository root:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Keep this terminal running and open `http://127.0.0.1:5173`.

Vite proxies `/api`, `/services`, and `/static` to Django at
`http://127.0.0.1:8000` by default. The `/static` proxy serves the Django
service index stylesheet when opening `/services/` through Vite.
These instructions require ports
8000 and 5173 to be available.

If you intentionally use another frontend origin, update
`FRONTEND_ORIGINS` in the Django terminal and restart Django.

### Optional combined development launcher

After installing both sets of dependencies, applying migrations, and
preparing demo data, stop any separately running Django/Vite services.

With the virtual environment activated, run from the repository root:

```bash
python scripts/run_dev.py
```

The launcher uses:

- Django: `http://127.0.0.1:8000`
- Frontend: `http://127.0.0.1:5173`

It checks port availability and waits for the backend health response
and frontend HTTP response before reporting readiness.

Press Ctrl+C to stop both services. Backend automatic reloading is
disabled, so restart the launcher after changing Python code.
Vite frontend hot updates remain available.

The separate two-terminal startup instructions are also supported.

## Environment variables

| Variable | Development default | Purpose |
| --- | --- | --- |
| `TEAMFLOW_ENV` | `development` | Set to `production` to enable strict startup guardrails |
| `DJANGO_SECRET_KEY` | Local debug-only fallback | Required in production; use a random value of at least 50 characters |
| `DJANGO_DEBUG` | `True` outside production | Must be `False` in production |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost,testserver` | Comma-separated host names; explicitly configure in production |
| `FRONTEND_ORIGINS` | Local Vite origins | Comma-separated CORS/CSRF origins; production values must use HTTPS |
| `TEAMFLOW_DB_PATH` | `backend/db.sqlite3` | SQLite database path |
| `TEAMFLOW_CACHE_DIR` | `backend/cache` | Shared file cache for throttles across application workers |
| `TEAMFLOW_STATIC_ROOT` | `backend/staticfiles` | Collected backend static files served by Nginx |
| `TEAMFLOW_MEDIA_ROOT` | `backend/media` | Uploaded media directory served by Nginx |
| `TEAMFLOW_TIME_ZONE` | `Australia/Sydney` | Django time zone |
| `TEAMFLOW_SECURE_COOKIES` | Production-aware | Enables secure session, CSRF, and JWT cookies; required in production |
| `TEAMFLOW_SSL_REDIRECT` | Production-aware | Redirects public traffic to HTTPS; required in production |
| `TEAMFLOW_HSTS_SECONDS` | `31536000` in production | HTTP Strict Transport Security lifetime |
| `TEAMFLOW_HSTS_INCLUDE_SUBDOMAINS` | `True` in production | Applies HSTS to subdomains |
| `TEAMFLOW_HSTS_PRELOAD` | `True` in production | Adds the HSTS preload directive |
| `TEAMFLOW_SEED_DEMO` | Not used by local Django | Docker startup defaults to `False`; supplied Compose configuration sets `True` for one-time demo seeding |
| `TEAMFLOW_API_URL` | `http://127.0.0.1:8000` | Vite proxy target; configure in the frontend terminal |
| `EXTERNAL_API_TIMEOUT_SECONDS` | `3` | Open-Meteo request timeout |
| `EXTERNAL_WEATHER_CACHE_SECONDS` | `1800` | Fresh weather snapshot lifetime |

Open-Meteo does not require an API key for this non-commercial demo
endpoint. The application validates responses, limits response size
and request time, stores successful snapshots, serves stale data during
provider outages, and returns a safe unavailable response if no snapshot
exists.

## Demo accounts

The seed command creates local demonstration accounts. Credentials are
documented here and are not displayed on the sign-in pages.
`--reset-passwords` also restores the passwords below for existing
demo users.

Rerunning the seed command restores seeded teams, appointments, players,
and starting slots. Use it for demo setup rather than preserving edited
demo data.

| Role | Sign-in identifier | Password | Entry point |
| --- | --- | --- | --- |
| Supporter | `fan@teamflow.demo` | `Fan@12345` | `/login` |
| Manager | `12345` | `Manager@123` | `/login` |
| Administrator | `admin@teamflow.demo` | `Admin@12345` | `/control/login` |

Additional legacy manager IDs are `1`, `34896`, `678`, and `912`, each
with the demo password `Manager@123`.

Demo credentials are for local assessment only. Do not seed them in
a public deployment.

## Verification

### Backend

From the repository root with the virtual environment activated:

```bash
cd backend
python manage.py makemigrations --check --dry-run
python manage.py check
python -m coverage erase
python -m coverage run --branch --source=core,administration_panel manage.py test
python -m coverage report -m --omit="*/migrations/*,*/test/*,*/test*.py" --fail-under=85
```

### Frontend

From the repository root:

```bash
cd frontend
npm ci
npm audit
npm audit --omit=dev
npm run format:check
npm run lint
npm run build
```

Use `npm run format` in `frontend` to format JavaScript, JSX and CSS under
`src`. The committed Prettier configuration uses two-space indentation,
single quotes, no statement semicolons and a 100-character target line width.
`npm run format:check` verifies the same files without changing them.

### Browser acceptance tests

Install the browser binaries after `npm ci`:

```bash
cd frontend
npx playwright install chromium firefox
```

Then, from the repository root with the virtual environment activated:

```bash
python scripts/run_e2e.py
```

With desktop Google Chrome installed, run its separate configuration:

```bash
python scripts/run_e2e.py --config=playwright.chrome.config.js
```

The runner creates and seeds a temporary database, starts isolated
Django/Vite services, runs browser checks, and stops its services.
Browser-test mutations do not use the application database.

### Recorded dependency-upgrade verification

On 2026-10-15:

- Frontend dependency installation, ESLint, and production build passed.
- Frontend full and runtime-only npm audits reported zero known
  vulnerabilities.
- After the backend dependency upgrade, `pip check` passed and
  `pip-audit -r requirements.txt` reported no known vulnerabilities.
- Django system checks passed and no migration changes were detected.
- All 148 backend tests passed.
- Combined line/branch coverage was 100% across 1519 statements and
  330 branches in `core` and `administration_panel`, excluding test
  files and migration source.
- After the backend dependency upgrade, Chromium 8/8, Firefox 8/8,
  and Google Chrome 8/8 passed.
- Browser-test services stopped successfully after both runs.

Audit results reflect the advisory data available at scan time.
Coverage applies only to the stated source set. These checks do not
prove correctness for every possible input or guarantee a grade.

The test matrix, commands, and dated results are documented in
[docs/TESTING.md](docs/TESTING.md).

## Docker

The backend image copies `backend/` into `/app`, placing `manage.py`,
the settings package, `core`, and `administration_panel` in the working
directory. Local database, cache, media, and collected static files are
excluded from the build context.

From the repository root:

```bash
cp .env.example .env
# Replace DJANGO_SECRET_KEY in .env first.
docker compose up --build
```

On Windows PowerShell, use:

```powershell
Copy-Item .env.example .env
```

The configured application URL is `http://localhost:8080`.
Nginx serves the compiled frontend and proxies REST, XML, and SOAP
routes to Gunicorn. SQLite data and the shared throttle cache use
the named Docker volume.

The supplied Compose configuration sets:

- `TEAMFLOW_ENV=development`
- `DJANGO_DEBUG=False`
- Local hosts and origins
- `TEAMFLOW_SECURE_COOKIES=False`
- `TEAMFLOW_SEED_DEMO=True`

Changing these entries in `.env` alone has no effect. Demo seeding
runs once per data volume, guarded by `/app/data/.demo-seeded`.

This configuration is a local HTTP demo. Public deployment requires
an appropriate deployment configuration, trusted HTTPS proxy,
production environment settings, strong secret, explicit hosts and
HTTPS origins, secure cookies, HTTPS redirect, and positive HSTS
lifetime.

Disable demo seeding for public deployment and run
`python manage.py check --deploy` with the actual production environment.

Docker execution and production checks were not rerun as part of the
2026-10-15 local dependency regression recorded above.

## Main interfaces

- Application: `/`
- Supporter login: `/login`
- Manager workspace: `/manager`
- Custom administrator login: `/control/login`
- REST API: `/api/`
- Health check: `/api/health/`
- Match-day weather: `/api/weather/`
- XML feed: `/services/league.xml`
- SOAP endpoint: `/services/league.soap`
