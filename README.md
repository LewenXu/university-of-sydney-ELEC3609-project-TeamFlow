# TeamFlow Full-Stack Platform

TeamFlow is an internet-facing league and team-management application built with Django REST Framework and React. It provides three role-specific experiences in one system: a public supporter site, a manager workspace, and a custom administrator control panel.

The application implements the submitted Assignment 1 SRS through Django models, database constraints, transactional services, AJAX APIs, and a responsive React interface. See the [28-requirement implementation map](docs/SRS_IMPLEMENTATION.md) for acceptance evidence.

## What the application does

### Supporters

- Browse and search active clubs without a page reload.
- Inspect full rosters, the five active slots, manager details, and waitlist depth.
- Register, sign in, edit a profile, and keep a session in HttpOnly cookies.
- Add and remove favourites explicitly; the dashboard retains inactive and archived favourites with their status and removal controls.
- Read published league announcements.
- View current Sydney match-day weather from Open-Meteo, with a persistent cache and safe stale-data fallback.

### Managers

- Sign in with an email, username, or preserved legacy manager ID.
- Accept an eligible team appointment only while unassigned, or withdraw from the current appointment before choosing another club.
- Sign players to a team waitlist.
- Assign eligible players to empty positions among five active slots; conflicts are rejected without changing the lineup.
- Return a player to the waitlist without deleting the player or changing team ownership.

### League administrators

- Use an independent `/control/login` entry point and role-protected APIs.
- View operational metrics, roster distribution, account roles, and recent activity.
- View and edit supporter/manager accounts and teams; assign, atomically replace, or remove manager appointments. Administrator accounts are provisioned through trusted management commands.
- Manage players and announcements as optional extensions through the same limited control panel.
- Filter and paginate records and export an audit page as CSV.
- Review append-only audit records for privileged mutations.

## Architecture

| Layer | Implementation |
| --- | --- |
| Presentation | React 19, React Router, responsive CSS, Axios AJAX |
| API/application | Django 5.2, Django REST Framework, domain service layer |
| Persistence | Django ORM, migrations, SQLite for local/demo deployment |
| Authentication | SimpleJWT in HttpOnly cookies, revocable login sessions, CSRF, role permissions, shared throttling, temporary lockout |
| Interoperability | JSON REST, XML league feed, SOAP XML envelope, Open-Meteo integration |
| Operations | Custom admin UI, audit records, health endpoint, Docker, Nginx, Gunicorn |

The main directories are:

```text
Thu-13-16-Group09/
|-- backend/
|   |-- manage.py                # Django command entry point
|   |-- backend/                 # Django settings, root routes, and WSGI/ASGI
|   |-- core/                    # Models, services, public/manager APIs, XML/SOAP
|   `-- administration_panel/    # Custom administrator APIs
|-- frontend/
|   |-- src/pages/public/
|   |-- src/pages/manager/
|   |-- src/pages/admin/
|   `-- e2e/                    # Playwright browser tests
|-- docs/
|-- scripts/run_dev.py
|-- requirements.txt
`-- docker-compose.yml
```

See [Architecture](docs/ARCHITECTURE.md), [API reference](docs/API.md), [testing](docs/TESTING.md), [feature migration](docs/FEATURE_MIGRATION.md), and [SRS implementation](docs/SRS_IMPLEMENTATION.md) for reviewable implementation evidence.

## Direct dependencies

Backend dependencies are pinned in `requirements.txt`:

| Package | Version | Purpose |
| --- | ---: | --- |
| Django | 5.2.6 | Web framework, ORM, migrations, security middleware |
| djangorestframework | 3.16.1 | JSON API views, serializers, permissions, throttling |
| djangorestframework-simplejwt | 5.5.1 | JWT access/refresh tokens and refresh-token blacklist |
| django-cors-headers | 4.9.0 | Credentialed development-origin handling |
| gunicorn | 23.0.0 | Production WSGI server |
| coverage | 7.10.6 | Backend line and branch coverage |

Frontend direct dependencies are declared in `frontend/package.json` and locked by `frontend/package-lock.json`:

| Package | Declared version | Purpose |
| --- | ---: | --- |
| React / React DOM | ^19.1.1 | Component UI |
| React Router DOM | ^7.9.1 | Public, manager, and admin routes |
| Axios | ^1.12.2 | AJAX client, cookies, CSRF, token refresh |
| React Icons | ^5.0.1 | Interface icons |
| Vite | ^7.1.6 | Development and production build |
| Playwright | ^1.61.1 | Chromium and Firefox end-to-end tests |
| ESLint | ^9.35.0 | Static analysis and React hooks checks |

## Local setup

Prerequisites: Python 3.11 or newer, Node.js 20.19.x or newer in the 20.x series, or Node.js 22.12 or newer, and npm (the Node.js requirement comes from the locked Vite dependencies).

Start each command block below from the repository root unless another directory is stated. On macOS/Linux, use `python3` instead of `python` before activating the virtual environment if that is how Python is installed.

### 1. Configure an optional explicit development secret

Local debug mode has a clearly marked development-only fallback secret. To override it for the current terminal, generate and export a random value:

Windows PowerShell:

```powershell
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(64))"
```

macOS/Linux:

```bash
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
```

Django does not automatically load `.env` or `.env.example` during a local `manage.py` run; export any overrides in the terminal running Django. For Docker Compose, copy `.env.example` to `.env`; only variables referenced with `${...}` in `docker-compose.yml` are read from it. Other container settings are fixed in the Compose file.

### 2. Start Django

Windows PowerShell:

```powershell
python -m venv venv
./venv/Scripts/Activate.ps1
pip install -r requirements.txt
Set-Location backend
python manage.py migrate
python manage.py seed_demo --reset-passwords
python manage.py runserver
```

macOS/Linux:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py seed_demo --reset-passwords
python manage.py runserver
```

Django listens on `http://127.0.0.1:8000` by default.

### 3. Start React in another terminal

```bash
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api` and `/services` to Django at `http://127.0.0.1:8000` by default. Keep port 5173 available: if Vite selects another port, update `FRONTEND_ORIGINS` in the Django terminal to match and restart Django.

### Optional combined development launcher

After installing backend and frontend dependencies, applying migrations,
and preparing demo data as described above, activate the virtual
environment and run this command from the repository root:

```bash
python scripts/run_dev.py
```

The launcher uses Django at http://127.0.0.1:8000 and Vite at
http://127.0.0.1:5173. It checks port availability and waits for the
backend health endpoint and frontend HTTP response before reporting
readiness.

Press Ctrl+C to stop both services. Backend automatic reloading is
disabled, so restart the launcher after changing Python code.
Vite frontend hot updates remain available.

The separate two-terminal startup instructions above are also supported.

## Environment variables

| Variable | Development default | Purpose |
| --- | --- | --- |
| `TEAMFLOW_ENV` | `development` | Set to `production` to enable strict startup guardrails. |
| `DJANGO_SECRET_KEY` | Local debug-only fallback | Required in production; use a random value of at least 50 characters. |
| `DJANGO_DEBUG` | `True` outside production | Must be `False` in production. |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost,testserver` | Comma-separated HTTP host names; explicit value required in production. |
| `FRONTEND_ORIGINS` | Local Vite origins | Comma-separated CORS/CSRF origins; production values must use HTTPS. |
| `TEAMFLOW_DB_PATH` | `backend/db.sqlite3` | SQLite database path. |
| `TEAMFLOW_CACHE_DIR` | `backend/cache` | Shared file cache for throttles across Gunicorn workers. |
| `TEAMFLOW_TIME_ZONE` | `Australia/Sydney` | Django time zone. |
| `TEAMFLOW_SECURE_COOKIES` | Production-aware | Enables secure session, CSRF, and JWT cookies. Required in production. |
| `TEAMFLOW_SSL_REDIRECT` | Production-aware | Redirects public traffic to HTTPS. Required in production. |
| `TEAMFLOW_HSTS_SECONDS` | `31536000` in production | HTTP Strict Transport Security lifetime. |
| `TEAMFLOW_HSTS_INCLUDE_SUBDOMAINS` | `True` in production | Applies HSTS to subdomains. |
| `TEAMFLOW_HSTS_PRELOAD` | `True` in production | Adds the HSTS preload directive. |
| `TEAMFLOW_SEED_DEMO` | Not used by local Django | Docker startup defaults to `False`, but the supplied Compose file fixes it to `True` for one-time demo seeding. |
| `TEAMFLOW_API_URL` | `http://127.0.0.1:8000` | Vite proxy target; set in the frontend terminal if Django uses a different address. |
| `EXTERNAL_API_TIMEOUT_SECONDS` | `3` | Open-Meteo request timeout. |
| `EXTERNAL_WEATHER_CACHE_SECONDS` | `1800` | Lifetime of a fresh weather snapshot. |

Open-Meteo does not require an API key for this non-commercial demo endpoint. The application validates its response, limits response size and request time, stores successful snapshots, serves a stale snapshot during a provider outage, and returns a safe unavailable response when no snapshot exists.

## Demo accounts

The seed command creates local demonstration accounts. `--reset-passwords` also restores the passwords below for existing demo users. Rerunning the seed command restores seeded teams, manager appointments, players, and active slots, so use it for demo setup rather than to preserve edited demo data:

| Role | Sign-in identifier | Password | Entry point |
| --- | --- | --- | --- |
| Supporter | `fan@teamflow.demo` | `Fan@12345` | `/login` |
| Manager | `12345` | `Manager@123` | `/login` |
| Administrator | `admin@teamflow.demo` | `Admin@12345` | `/control/login` |

Additional legacy manager IDs are `1`, `34896`, `678`, and `912`, each with the local demo password `Manager@123`. Demo credentials are for local assessment only. Do not seed them in a public deployment.

## Verification

From the repository root with the virtual environment activated, run backend checks and tests:

```bash
cd backend
python manage.py makemigrations --check --dry-run
python manage.py check
python -m coverage erase
python -m coverage run --branch --source=core,administration_panel manage.py test
python -m coverage report -m --omit="*/migrations/*,*/test/*,*/test*.py" --fail-under=85
```

In a terminal at the repository root, run frontend static checks and the production build:

```bash
cd frontend
npm ci
npm run lint
npm run build
```

From the repository root, install both browser engines once after `npm ci`:

```bash
cd frontend
npx playwright install chromium firefox
```

Then run the isolated browser suite from the repository root with the virtual environment activated:

```bash
python scripts/run_e2e.py
```

The runner creates and seeds a temporary database, starts its own
Django/Vite services, and stops them after the browser checks.
Browser-test mutations are isolated from the application database.

After repairing test discovery, the standard backend command discovered
and passed all 148 tests. Combined line/branch coverage was 100% for
core and administration_panel, excluding tests and migrations.
The 85% coverage gate passed. The 110-test / 95% result in
docs/TESTING.md is a historical baseline.

The detailed test matrix and historical release checks are in [docs/TESTING.md](docs/TESTING.md). Its `backend/backend` command paths are outdated; use the `backend` directory shown here.

## Docker

The backend image copies `backend/` into `/app`, placing `manage.py`, the Django settings package, `core`, and `administration_panel` in the working directory. Local database, cache, media, and collected static files are excluded from the build context.

From the repository root, start the local demo with Docker Compose:

```bash
cp .env.example .env
# Replace DJANGO_SECRET_KEY in .env first.
docker compose up --build
```

On Windows PowerShell, use `Copy-Item .env.example .env` for the first command. The configured application URL is `http://localhost:8080`. Nginx is configured to serve the compiled React application and proxy REST, XML, and SOAP routes to Gunicorn. SQLite data and the shared throttle cache use the named Docker volume.

The Compose configuration fixes `TEAMFLOW_ENV=development`, `DJANGO_DEBUG=False`, local hosts/origins, `TEAMFLOW_SECURE_COOKIES=False`, and `TEAMFLOW_SEED_DEMO=True`. Changing these entries in `.env` alone has no effect. Demo seeding runs once per data volume, guarded by `/app/data/.demo-seeded`.

This is a local HTTP demo configuration. An internet deployment requires changes to the Compose environment (or a separate deployment configuration), a trusted HTTPS proxy, `TEAMFLOW_ENV=production`, a strong secret, explicit hosts and HTTPS origins, secure cookies, HTTPS redirect, and a positive HSTS lifetime. Disable demo seeding for that deployment and run `python manage.py check --deploy` with its actual environment.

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
