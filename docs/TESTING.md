# Testing and Verification

## Latest Recorded Verification

Dependency-upgrade verification was completed on 2026-10-15.

### Backend

The following versions were installed:

| Package | Version |
| --- | --- |
| Django | 5.2.18 |
| Django REST Framework | 3.17.2 |
| PyJWT | 2.15.1 |
| sqlparse | 0.6.0 |

Other fixed dependencies are listed in
[requirements.txt](../requirements.txt).

Recorded results:

- `pip check`: no broken requirements.
- `pip-audit -r requirements.txt`: no known vulnerabilities found.
- Django system checks: passed.
- Migration drift check: no changes detected.
- Default Django test discovery: 148 tests.
- Backend tests: 148/148 passed.
- Combined line/branch coverage: 100% across 1519 statements and
  330 branches in `core` and `administration_panel`.
- Test files and migration source were excluded from that coverage
  denominator.
- The 85% coverage gate passed.

### Frontend and Browsers

The frontend dependency upgrade was verified on 2026-10-15:

- `npm ci`: passed.
- `npm audit`: zero known vulnerabilities.
- `npm audit --omit=dev`: zero known vulnerabilities.
- ESLint: passed.
- Production build: passed.

After the backend dependency upgrade, browser regression was rerun:

| Browser | Result |
| --- | --- |
| Chromium | 8/8 passed |
| Firefox | 8/8 passed |
| Installed Google Chrome | 8/8 passed |

Both browser runs completed successfully and stopped their spawned
test services.

The installed Chrome version was not captured in the supplied
2026-10-15 verification output. The historical Chrome version below
must not be treated as the version used in this run.

Vulnerability results reflect advisory data available at scan time.
Passing tests and coverage support the executed scenarios and stated
source scope. They do not prove correctness for every possible system
state, measure SRS compliance, or guarantee a grade.

## Historical Verification

On 2026-10-14, after repairing test discovery and before the later
development-launcher and dependency changes:

- All 148 backend tests passed.
- Combined application line/branch coverage was 100%.
- The 85% coverage gate passed.
- Django system checks passed.
- No migration changes were detected.

Historical browser verification on 2026-10-08 recorded:

- Google Chrome: 8/8 passed.
- Chromium: 8/8 passed.
- Firefox: 8/8 passed.
- Chrome version: 154.0.8037.98.

Historical frontend lint/build, production-configuration, and manual
database-migration results must be read with their original dates
and scope.

Production checks, Docker execution, and the historical manual
application-database upgrade were not rerun as part of the
2026-10-15 verification described above.

The 2026-10-15 backend suite did rerun automated migration tests using
disposable test databases.

## Backend Test Commands

Start from the repository root with the project virtual environment
activated:

```bash
cd backend
python manage.py test --verbosity 2
python manage.py check
python manage.py makemigrations --check --dry-run
```

Core tests are located in `backend/core/test/`.
Administrator tests are located in `backend/administration_panel/`.

To run only core tests from the repository root:

```bash
python backend/manage.py test core.test
```

The repository root itself has no `manage.py`.

### Coverage

From the `backend` directory:

```bash
python -m coverage erase
python -m coverage run --branch --source=core,administration_panel manage.py test
python -m coverage report -m --omit="*/migrations/*,*/test/*,*/test*.py" --fail-under=85
```

Migration behaviour is tested independently even though migration
source is excluded from the coverage denominator.

Concurrency tests use temporary file databases. The backend suite does
not load its fixtures into the application database.

### Backend Test Matrix

The suite covers:

- Public homepage data and AJAX team search.
- Supporter registration and HttpOnly authentication cookies.
- Original manager ID authentication.
- Rejection of administrator accounts at public login.
- Five-slot domain validation.
- Returning a starting player to the waiting list without deleting
  the player.
- Favourite addition and removal.
- XML and SOAP well-formedness.
- One-manager-per-team database constraints.
- Independent administrator login.
- Administrator dashboard and pagination.
- Audit evidence after privileged mutations.
- Published announcement visibility.
- Open-Meteo success, fresh-cache reuse, malformed-data rejection,
  stale-cache fallback, and safe failure without cached data.
- Cookie JWT and CSRF enforcement.
- Token rotation and refresh-token blacklisting.
- Login lockout and shared throttle configuration.
- Administrator create, update, delete, filtering, self-protection,
  and audit paths.
- Archived-team, released-player, and unassigned-manager edge cases.
- All 28 Assignment 1 FRs through success, rejection, and
  unchanged-state assertions.
- Fixed reference rows, foreign keys, integer domains, SQL ranges,
  and appointment-pair constraints.
- Logout revocation of access and rotated refresh tokens,
  independent sessions, and account deactivation.
- Complete rosters including released players, unassigned-only
  team claims, and idempotent favourites.
- Atomic manager replacement and rollback following failed
  player/slot cleanup.
- Historical-schema upgrades in disposable subprocess databases,
  invalid-data refusal, reverse/reapply behaviour, and reference-data
  restoration after flush.
- Simultaneous SQLite writes for competing appointments,
  slot conflicts, and refresh/logout races.

## Frontend Checks

From the repository root:

```bash
cd frontend
npm ci
npm audit
npm audit --omit=dev
npm run lint
npm run build
```

The Vite build checks production compilation. ESLint checks configured
JavaScript and React rules, including hooks and unused values.

Dependency scans do not replace application security tests.

## Browser Acceptance Tests

### Browser Installation

After installing frontend dependencies, run from the repository root:

```bash
cd frontend
npx playwright install chromium firefox
```

Install desktop Google Chrome separately to use the Chrome-channel
configuration.

### Chromium and Firefox

From the repository root with the virtual environment activated:

```bash
python scripts/run_e2e.py
```

The default configuration runs eight flows in each browser:
16 tests in total.

### Google Chrome

Assignment 2 identifies desktop Google Chrome as the primary assessment
browser. With Chrome installed, run from the repository root:

```bash
python scripts/run_e2e.py --config=playwright.chrome.config.js
```

This configuration runs the same eight flows using the installed
Google Chrome executable.

Chrome results are written to:

- `frontend/playwright-chrome-report/`
- `frontend/test-results-chrome/`

The separate directories preserve the default browser-run results.

### Isolation and Cleanup

The browser runner:

1. Creates a temporary database and cache.
2. Applies migrations.
3. Seeds disposable demo data.
4. Starts Django and Vite on local test ports.
5. Runs Playwright serially.
6. Stops its spawned services.
7. Cleans up temporary resources.

Browser tests mutate fixtures. Use the isolated runner rather than
pointing them at an application database containing data you want
to retain.

Only the explicitly started test server imports `backend.e2e_settings`
with test-specific authentication throttle rates.

Normal application settings retain login throttling at 10/minute and
registration throttling at 5/hour. Backend security tests check those
normal settings and their behaviour.

`TEAMFLOW_API_URL` configures the frontend proxy. Its ordinary
development default is `http://127.0.0.1:8000`.

### Browser Flow Matrix

Each browser runs these eight flows:

1. Public team discovery and weather availability.
2. Legacy manager authentication and roster access.
3. Independent administrator login and control-centre access.
4. Visible API failure and retry.
5. Keyboard-accessible announcement modal and administrator CRUD.
6. Supporter registration, profile editing, archived favourites,
   and logout.
7. Manager claims, complete rosters, empty-slot selection,
   and appointment expiry.
8. Account viewing/editing/activation and team
   creation/editing/assignment/replacement/withdrawal.

Failure screenshots, traces, and HTML reports are generated under
ignored frontend result directories.

## Backend Dependency Audit

Use a separate tool environment so scanner dependencies are not added
to the application dependency list.

The following commands are for Windows Git Bash, from the repository
root:

```bash
python -m venv /tmp/teamflow-pip-audit
/tmp/teamflow-pip-audit/Scripts/python.exe -m pip install pip-audit
/tmp/teamflow-pip-audit/Scripts/python.exe -m pip_audit -r requirements.txt
```

For macOS/Linux:

```bash
python -m venv /tmp/teamflow-pip-audit
/tmp/teamflow-pip-audit/bin/python -m pip install pip-audit
/tmp/teamflow-pip-audit/bin/python -m pip_audit -r requirements.txt
```

The audit resolves dependencies from `requirements.txt` and checks
available advisory records. It does not constitute a source-code
security audit or prove the absence of unknown vulnerabilities.

## Manual Release Checklist

The following checklist describes checks to perform. Its presence does
not mean every item was rerun in the latest recorded verification.

1. Register a new supporter and refresh the browser; the session
   should survive.
2. Search for `Eels`, add the team to favourites, and confirm it
   appears on `/dashboard`.
3. Log in as manager `12345`; return an occupied slot to the waiting
   list and assign an ACTIVE waiting player to the empty slot.
4. Confirm occupied-slot replacement is rejected without changing
   the existing lineup.
5. Remove a slot assignment and confirm the player still exists.
6. Log in at `/control/login`, change a team status, and inspect
   `/control/audit`.
7. Publish an announcement and confirm public homepage visibility.
8. Open XML and SOAP endpoints and check their content types.
9. Verify the combined development launcher starts both services,
   detects occupied ports, and cleans up after Ctrl+C.
10. Run `python manage.py check --deploy` with explicit production
    environment settings if validating that configuration.

Use [SRS_IMPLEMENTATION.md](SRS_IMPLEMENTATION.md) to map the
28 requirements, including rejection behaviour.

The submitted video, report, technical interview, and genuine
repository collaboration evidence must also satisfy the course
instructions.

## Login Input Validation Verification — 2026-10-15

Both login endpoints now validate credential types and lengths before
authentication. Username lookup follows Django's normalization rules.

- Added 12 login boundary regression tests; all passed.
- Full backend suite: 160/160 passed.
- Scoped line/branch coverage: 100%, covering 1546 statements and
  340 branches in core and administration_panel, excluding tests
  and migration source.
- Chromium 8/8, Firefox 8/8, Google Chrome 8/8 passed.
- Browser-test services stopped successfully after both runs.

This verification covers login input validation. Logout failure feedback
is verified in the following section. Weather API resilience remains
a separate pending change.

## Logout failure feedback verification — 2026-10-15

Logout failure and retry behaviour was verified for supporter and
administrator accounts.

- Network and server failures display an error and allow another attempt.
- Failed logout requests preserve the authenticated session.
- Retrying successfully logs the user out.
- Reloading after successful logout preserves the signed-out state.
- Frontend lint and production build passed.
- Targeted logout tests: 8/8 passed across Chromium and Firefox.
- Full browser regression: Chromium 12/12, Firefox 12/12,
  and installed Google Chrome 12/12 passed.
- Both full browser runs stopped their spawned services.

The targeted logout tests are included in the full regression totals.
Backend unit tests were not rerun as part of this frontend change.

## Weather response validation verification — 2026-10-15

Weather provider responses are validated before being cached.

- Invalid response structures, numeric values, timestamps and display
  units are rejected through ExternalWeatherError.
- Malformed JSON and invalid UTF-8 are handled safely.
- Invalid provider responses do not overwrite an existing valid snapshot.
- Expired snapshots remain available as explicitly stale fallback data.
- Without a cached snapshot, invalid responses return a controlled
  unavailable result.
- Targeted backend tests: 35/35 passed.
- Full backend suite: 176/176 passed.
- Combined application line/branch coverage: 100%, covering 1580
  statements and 358 branches, excluding tests and migrations.
- Django system and migration drift checks passed.
- Browser regression: Chromium 12/12, Firefox 12/12 and Google
  Chrome 12/12 passed.
- Spawned browser-test services stopped successfully.

Concurrent weather cache refresh coordination is verified in the
following section.

## Weather cache concurrency verification — 2026-10-15

Weather cache refreshes use a shared database lease with expiring ownership.

- One process refreshes each cache key while its lease remains valid.
- Competing requests return explicitly stale cached data when available,
  or a controlled unavailable result when no snapshot exists.
- Expired leases can be reclaimed.
- Previous owners cannot overwrite newer results or release another
  owner's lease.
- Provider failures introduce a short retry cooldown.
- Provider requests run outside the refresh publication transaction.
- Independent-process tests passed using an isolated SQLite database.
- Targeted weather tests: 51/51 passed.
- Full backend suite: 192/192 passed.
- Combined application line/branch coverage: 100%, covering 1628
  statements and 366 branches, excluding tests and migrations.
- Django system and migration consistency checks passed.
- Migration core.0004_external_api applied successfully.
- Browser regression: Chromium 12/12, Firefox 12/12 and Google
  Chrome 12/12 passed.
- Spawned browser-test services stopped successfully.

Lease expiry allows recovery from an abandoned refresh. If an original
worker continues beyond its lease, provider requests may overlap;
expired ownership prevents its result from overwriting newer data.

## Team slug validation verification — 2026-10-15

Duplicate explicit team slugs return a field-level HTTP 400 response.

- Creating or editing a team with another team's slug is rejected.
- Editing a team without changing its own slug remains valid.
- Partial updates without a slug preserve the existing slug.
- Missing or blank slugs retain automatic generation and suffix handling.
- Deterministic tests simulate a slug being occupied after validation
  and exercise the actual database uniqueness constraint.
- Rejected updates preserve team data and manager appointments.
- Unrelated integrity errors are not mislabeled as slug conflicts.
- Targeted slug tests: 10/10 passed.
- Full backend suite: 202/202 passed.
- Combined application line/branch coverage: 99%, with 1650 statements,
  370 branches and one uncovered statement, excluding tests and migrations.
- Django system and migration checks passed; no new migration was required.
- Existing browser regression: Chromium 12/12, Firefox 12/12 and
  Google Chrome 12/12 passed.
- Spawned browser-test services stopped successfully.

The new slug scenarios are covered by backend tests. The existing browser
suite verifies regression behaviour and does not add dedicated slug cases.

## Username normalization verification — 2026-10-15

Registration, supporter profile updates and administrator account
creation share the same username normalization and validation rules.

- Usernames are normalized using Django's NFKC normalization before
  character, normalized-length and uniqueness validation.
- Non-string, blank and overlong usernames are rejected.
- Normalized collisions return field-level HTTP 400 errors.
- Profile updates exclude the current account from uniqueness checks.
- Username availability is rechecked inside the save transaction.
- Rejected profile updates preserve stored account data.
- Manager account and profile creation remain atomic.
- Password similarity checks use the canonical username.
- Canonical and compatible Unicode usernames were verified through login.
- The local account scan found no non-canonical usernames or potential
  normalized collisions.
- Targeted tests: 17/17 passed.
- Full backend suite: 219/219 passed.
- Application line/branch coverage: 99%, with 1676 statements,
  372 branches and three uncovered statements, excluding tests and migrations.
- Django system checks passed; no migration changes detected.
- Existing browser regression: Chromium 12/12, Firefox 12/12 and
  Google Chrome 12/12 passed.
- Spawned browser-test services stopped successfully.

Post-validation collision tests simulate competing writes deterministically.
They are not multi-process concurrency tests. Dedicated normalization
scenarios are covered by backend tests.

## Request body structure verification — 2026-10-15

Logout, token refresh, manager assignment, lineup allocation and
administrator assignment endpoints validate the top-level request body.

- Non-object JSON bodies return HTTP 400 without unhandled exceptions.
- Rejected requests preserve appointments, lineups, token records
  and audit records.
- Malformed logout requests do not revoke an existing session.
- Malformed refresh requests do not rotate existing refresh tokens.
- Empty logout requests remain supported.
- Missing refresh credentials retain the existing HTTP 401 response.
- Normal manager and administrator operations remain functional.
- Authentication, role restrictions and cookie CSRF checks remain enforced.
- Targeted request-body tests: 14/14 passed.
- Full backend suite: 233/233 passed.
- The 85% application coverage gate passed, excluding tests and migrations.
- Django system checks passed; no migration changes detected.
- Existing browser regression: Chromium 12/12, Firefox 12/12 and
  Google Chrome 12/12 passed.
- Spawned browser-test services stopped successfully.

Dedicated malformed-body scenarios are covered by backend tests.
This change validates top-level structure; ID parsing is addressed separately.

## Business ID validation

Added shared positive-integer validation for manager team assignment,
administrator manager assignment, manager lineup selection, and the
administrator player-directory team filter.

The validator rejects booleans, floats, null values, containers,
non-ASCII digits, non-positive values, excessively long numeric strings,
and values outside the supported database ID range. Lineup slot numbers
are restricted to 1–5.

Empty team filters remain optional. Invalid non-empty team filters now
return HTTP 400. Valid IDs for missing resources preserve each endpoint's
existing response behaviour.

Regression tests cover invalid inputs, valid integer and string IDs,
appointment replacement, withdrawal without a team ID, lineup selection,
cross-team player rejection, permissions, and unchanged database state
after rejected requests.

Verification:
- All 249 backend tests passed.
- The 85% coverage gate passed.
- Django system checks passed.
- No migration changes were detected.
- Chromium and Firefox browser checks: 24 passed.
- Google Chrome browser checks: 12 passed.

## Manager roster retry

Fixed the roster error-page retry callback so that React click events
are not passed to Axios as an AbortSignal.

Initial page loading retains AbortController cancellation.

Added browser regression tests for HTTP 503 and network failures.
Each scenario verifies the initial error state, another request during
a continuing outage, and successful roster recovery after the outage
ends. Successful recovery displays the roster and removes the retry UI.

Verification:
- Frontend lint passed.
- Frontend production build passed.
- Targeted Chromium/Firefox tests: 4 passed.
- Targeted Google Chrome tests: 2 passed.
- Complete Chromium/Firefox suite: 28 passed.
- Complete Google Chrome suite: 14 passed.

## Weather retry test verification

Replaced request-count-based weather failure simulation with an explicit
outage state. Initial requests remain unsuccessful until the test
deliberately enables recovery.

The test verifies:
- The initial unavailable state.
- Another HTTP request when retrying during a continuing outage.
- A usable retry button after another failure.
- Successful weather rendering after recovery.
- No main-frame navigation during retries.

Application code and React StrictMode were unchanged.

Verification:
- Frontend lint passed.
- Frontend production build passed.
- Targeted Chromium/Firefox tests, repeated five times per browser:
  10 passed.
- Targeted Google Chrome tests, repeated five times: 5 passed.
- Complete Chromium/Firefox suite: 30 passed.
- Complete Google Chrome suite: 15 passed.
- All browser verification used --retries=0.
- Spawned test services stopped successfully.