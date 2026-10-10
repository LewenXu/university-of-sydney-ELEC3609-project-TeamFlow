# Testing and verification

Verified on 2026-10-08: **110 backend tests pass**, with **95% combined line/branch coverage** for the application source set below. The enforced release gate is 85%. Coverage is not a percentage of SRS compliance or a guaranteed mark.

Final browser results: **24/24 passed** (installed Google Chrome 8/8, Chromium 8/8, Firefox 8/8), without retries. Google Chrome version tested: 154.0.8037.98. Frontend lint/build, Django system checks, migration drift checks and `check --deploy` with explicit production security settings passed. Both isolated browser runs exited successfully and stopped their spawned services. Local database migration verification is recorded in [SRS_VERIFICATION.json](SRS_VERIFICATION.json).

Core application test modules are grouped in `backend/backend/core/test/`. Run only that package with `python manage.py test core.test`, or use the command below to discover all backend tests, including administrator tests.

## Backend

```bash
cd backend/backend
python manage.py test --verbosity 2
python manage.py check
python manage.py makemigrations --check --dry-run
```

From the repository root, use `python backend/backend/manage.py test core.test`. The root directory itself has no manage.py.

The automated suite covers:

- public home and AJAX team search;
- supporter registration and HttpOnly cookies;
- original manager ID authentication;
- rejection of administrator accounts at public login;
- five-slot domain validation;
- active player → waitlist without deleting the player;
- favourites;
- XML and SOAP well-formedness;
- one-manager-per-team database constraint;
- independent administrator login;
- admin dashboard/pagination;
- audit evidence after privileged mutation;
- published announcement visibility.
- Open-Meteo success, fresh-cache reuse, malformed data rejection, stale-cache fallback and safe no-cache failure;
- real cookie JWT/CSRF enforcement, token rotation and refresh-token blacklist;
- concurrent-safe login lockout and shared throttle configuration;
- custom administrator create, update, delete, filtering, self-protection and audit paths;
- archived-team, released-player and unassigned-manager edge cases.
- all 28 Assignment 1 FRs with success, rejection and unchanged-state assertions;
- fixed reference rows, actual foreign keys, integer domains, SQL ranges and appointment pairs;
- logout revocation of access/rotated refresh tokens, independent sessions and deactivation;
- complete rosters including released players, unassigned-only claims and idempotent favourites;
- atomic manager replacement and rollback after failed player/slot cleanup;
- real historical-schema upgrades in disposable subprocess databases, invalid-data refusal, reverse/reapply and flush reference-data restoration;
- actual simultaneous SQLite writes for competing appointments, slot conflicts and refresh/logout races.

Optional coverage:

```bash
python -m coverage erase
python -m coverage run --branch --source=core,administration_panel manage.py test
python -m coverage report -m --omit="*/migrations/*,*/test/*,*/test*.py" --fail-under=85
```

Migration behaviour is tested independently even though migration source is excluded from the coverage denominator. Concurrency tests use temporary file databases. These tests do not load fixtures into the application database.

## Frontend

```bash
cd frontend
npm ci
npm run lint
npm run build
```

The Vite build is the required compilation gate. ESLint checks React hooks and unused values.

## Browser flows

Install the browser binaries once:

```bash
cd frontend
npx playwright install chromium firefox
```

Then, from the repository root with the virtual environment activated:

```bash
python scripts/run_e2e.py
```

Assignment 2 page 6 names Google Chrome as the primary assessment browser. With desktop Google Chrome installed, run the additional explicit Chrome channel from the repository root:

```bash
python scripts/run_e2e.py --config=playwright.chrome.config.js
```

The default configuration runs Chromium/Firefox (16 tests). The separate Chrome configuration runs the same eight flows using the installed Google Chrome executable and writes its own `frontend/playwright-chrome-report/` and `frontend/test-results-chrome/`, preserving the earlier results.

The runner creates a fresh temporary database/cache, migrates and seeds that database, starts Django/Vite on free local ports, runs the tests serially, and stops its servers. Browser tests mutate fixtures: use this isolated runner rather than a demonstration database containing work you want to retain.

Only the explicitly started test server imports backend.e2e_settings with test-specific authentication throttle rates. Normal application settings retain login 10/minute and registration 5/hour; backend tests check their security behaviour. TEAMFLOW_API_URL configures the test proxy and defaults to port 8000 during ordinary development.

The suite has eight flows in each browser (16 total): public discovery/weather; visible API failure and retry; legacy manager access/roster; independent admin login; keyboard modal interaction and announcements; supporter registration/profile/archived favourites/logout; manager claims/complete roster/empty slots/appointment expiry; account detail/edit/activation plus team create/edit/assign/replace/withdraw. Screenshots, failure traces and the HTML report are written under ignored frontend test-result directories.

## Manual release checklist

1. Register a new supporter and refresh the browser; the session must survive.
2. Search `Eels`, follow the club and verify it appears on `/dashboard`.
3. Log in as manager `12345`; return an occupied slot to the waitlist, then assign an ACTIVE waitlisted player to the empty slot. Occupied-slot replacement must be rejected.
4. Return that player to the waitlist; confirm the player still exists.
5. Log in at `/control/login`; change a team status and inspect `/control/audit`.
6. Publish an announcement and verify it appears on the public homepage.
7. Open the XML and SOAP endpoints and validate their content type.
8. Run `python manage.py check --deploy` with production environment variables.

Use [SRS_IMPLEMENTATION.md](SRS_IMPLEMENTATION.md) to demonstrate all 28 requirements, including rejected operations. Submission video, report, interview and genuine repository collaboration evidence must still satisfy the course instructions.
