# Testing and verification

Backend verification was completed on 2026-10-14 after repairing
Django test discovery:

- The default Django test command discovered all 148 backend tests.
- All 148 tests passed.
- Combined line/branch coverage was 100% for core and
  administration_panel, excluding test files and migration source.
- The measured source contained 1519 statements and 330 branches.
- The 85% coverage gate passed.
- Django system checks passed.
- No migration changes were detected.

These results were recorded after the test-directory repair, before
the subsequent development-launcher changes. They describe the
executed scenarios and do not guarantee a grade.

Historical browser verification recorded on 2026-10-08:
Google Chrome 8/8, Chromium 8/8, and Firefox 8/8 passed.
These browser results have not yet been rerun for the current revision.

Historical production-configuration and database-migration verification
should be read with their original dates and scope. They are not new
verification results for this revision.

Core tests are located in backend/core/test/.
Administrator tests are located in backend/administration_panel/.

## Backend

```bash
cd backend
python manage.py test --verbosity 2
python manage.py check
python manage.py makemigrations --check --dry-run
```

From the repository root with the virtual environment activated,
use `python backend/manage.py test core.test`.
The repository root itself has no manage.py.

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
