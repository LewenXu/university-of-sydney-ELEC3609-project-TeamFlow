# Testing and Verification

## Backend Service Boundaries — 2026-10-24

Verified on `fix/fix-backend-service-boundaries`.

- All 341 backend tests passed, including five new service/transaction cases.
- New tests verify profile audit failure rolls back changed fields, successful
  profile writes retain audit evidence, session-revocation failure rolls back
  role/profile creation, disallowed service fields are rejected, and player
  updates return accurate changes after one appointment check and slot cleanup.
- Eight installed Chrome role-change and manager-player CRUD cases passed
  without retries against the runner's disposable database.
- Existing role-transition, manager-ID conflict, permission, session revocation
  and audit rollback tests remain passing after moving account writes to a
  domain service.
- Django checks and whitespace checks passed. No migrations were detected.
- This backend refactor did not rerun the complete browser suite or remeasure
  coverage. No frontend source changed.

## Complete Audit CSV Verification — 2026-10-24

Verified working tree on branch `fix/fix-audit-csv-export`.

- All 336 backend tests passed, including twelve new CSV/audit cases covering all
  records beyond one page, ignored list filters, complete nested JSON details,
  Unicode and CSV escaping, formula prefixes, permission checks, empty exports,
  insert cutoffs and bounded query count.
- Five installed Google Chrome administrator-hardening cases passed with no
  retries against a disposable database. The real CSV download contains every
  audit record even while the visible list is filtered to zero records. Its
  filename, BOM, headers, row count and structured details were checked.
- Filtered and current-page CSV scopes match the shared list filters and
  pagination. Tests check actual account/team before-and-after values, omit
  unchanged fields, and reject invalid export scopes.
- Browser checks verify compact JSON changes with single-line ellipsis and selected CSV scope/filter
  parameters, and cover failed export retry, disabled duplicate requests
  during download, and the existing multi-page team selector cases.
- The export button screenshot was visually inspected. ESLint, production
  build, formatting check and whitespace checks passed.
- The complete browser suite and spreadsheet desktop applications were not
  rerun for this change.

## Administrator Account Role Verification — 2026-10-24

Verified working tree on branch `fix/fix-admin-account-roles`.

- Complete installed Google Chrome suite: 83/83 passed with `--retries=0`
  against a disposable database; spawned services stopped successfully.
  The Administrator role-edit screenshot was visually inspected.
- All 324 backend tests passed, including 16 role-transition cases covering
  supporter/manager/admin transitions, staff flags without superuser grants,
  manager ID validation, retained club data, old-session revocation,
  unchanged-session preservation, audit rollback and conflicting IDs.
- Administrator cases verify control-centre access, manager-profile cleanup,
  demotion to Manager/Supporter, self-change rejection, superuser exclusion
  and rejection of stale acting-administrator authority inside the transaction.
- Existing assertions were updated for the intended behaviour: website
  administrators are now visible/editable, ADMIN promotion is allowed,
  superuser grants remain ignored, and self-deactivation is rejected.
- Four targeted installed Google Chrome cases passed with no retries,
  including Administrator promotion, control-centre login, subsequent edit
  back to Manager and revocation of the previous administrator session.
  Existing Manager/Supporter, duplicate-ID and refresh-retry cases also pass.
- ESLint, production build, formatting check and all four CSV unit tests
  passed. Django checks passed and no migrations were detected.
- Backend coverage was not remeasured. Chromium and Firefox were not rerun.

The duplicate-ID race case injects a rival record after field validation;
it is not a new multi-process concurrency test. Browser fixtures use the
runner's disposable database.

## Manager Player CRUD Verification — 2026-10-24

Verified working tree on branch `fix/fix-manager-player-crud`.

- Complete installed Google Chrome suite: 79/79 passed with `--retries=0`
  against a disposable database; spawned services stopped successfully.
  The manager editor and roster-action screenshots were visually inspected.
- All 308 backend tests passed, including 12 new cases for manager player
  CRUD, invalid input, optional jersey clearing, status/slot integrity,
  foreign/free-agent/missing players, ownership overrides, inactive and
  absent assignments, roles, stale appointment checks and audit rollback.
- Four targeted installed Google Chrome cases passed without retries:
  signing/reading/editing/deleting an active player, edit-failure retention
  and Escape cancellation, and failed post-write refresh after update/delete.
- The active-player case temporarily returns an existing player to the
  waitlist, assigns the test player and restores the original selection in
  cleanup. All test data uses a disposable database.
- Browser tests check persisted fields after reload, inactive-player slot
  cleanup, delete cancellation/confirmation, cleared optional values,
  retained input on validation error and exactly one write after read failure.
- Frontend ESLint, build, format check and four CSV unit tests passed.
  Django system checks passed and no migrations were detected.
- Backend coverage was not remeasured. Chromium and Firefox were not rerun.

## Modern Web Verification — 2026-10-24

Verified working tree on branch `fix/fix-modern-web`, based on the
committed external API integration revision.

- Complete installed Google Chrome suite: 75/75 passed with `--retries=0`
  against a disposable database. Spawned services stopped successfully.
- Nine targeted Google Chrome cases in `e2e/modern-web.spec.js` passed with
  `--retries=0` after adding a pathname key to the suspense boundary.
  The initial delayed-navigation assertion exposed retention of the old
  page during a transition; the updated boundary now shows a loader while
  keeping public navigation visible.
- Module tests verify on-demand public page imports, no automatic loading
  of administrator/manager pages on the homepage, recoverable module-load
  failure, and anonymous redirects before protected page modules render.
- Directory tests cover debounced typing, hiding mismatched old results,
  cancellation with late responses, network/server errors and retry,
  retained data after refresh failure, navigation-free refresh recovery,
  and successful empty results followed by clearing search.
- Frontend ESLint, production build, formatting check and all four CSV
  unit tests passed. No runtime dependency was added.
- The production build emits 18 page chunks plus shared chunks. The entry
  JavaScript is 320.54 kB (102.62 kB gzip), compared with 414.64 kB
  (122.57 kB gzip) in the preceding revision. These are entry-file sizes,
  not total homepage transfer sizes or browser timing measurements;
  opening a page also loads its page/shared chunks. Stylesheets remain
  in the shared entry CSS.
- Backend source/schema are unchanged; backend tests and coverage were
  not rerun. Chromium and Firefox were not rerun for this revision.

Module-request interception runs against the Vite development server.
The production split is confirmed by build output; production-browser
performance was not benchmarked.

## External API Integration Verification — 2026-10-24

Verified working tree on branch `fix/fix-external-api-integration`, based
on the committed CSS/JavaScript refactor.

- Complete installed Google Chrome suite: 66/66 passed with `--retries=0`
  against a disposable database; spawned services stopped successfully.
  Cached and stale-weather screenshots were visually inspected.
- All 296 backend tests passed. The targeted weather suite passed 44/44,
  including six new tests with subcases in `test_weather_resilience.py`.
- Provider protocol errors are injected during connection and response
  reading, with and without a valid stale snapshot. Tests verify safe HTTP
  200 fallback, preservation of valid cache, failure cooldown and continued
  availability of home data.
- Cache tests cover malformed fresh data, valid replacement, an unavailable
  provider, an active competing lease and valid legacy data without units.
  Invalid JSON payload contents are never exposed as usable weather.
- Observation timestamps are verified for Sydney daylight-saving and
  standard-time offsets and for provider timestamps with explicit offsets.
  Warm-cache reads preserve observation time without another provider call.
- Five targeted Google Chrome tests passed with no retries. They cover
  cached observation/attribution display, stale refresh recovery after
  server/network failure, delayed weather with working club navigation,
  and a safe unavailable response followed by retry.
- Browser tests use America/New_York as the visitor timezone and verify
  display in Australia/Sydney. Refresh-failure tests retain observations
  and recover without another home-data GET or main-frame navigation.
- Frontend ESLint, production build, formatting check and all four CSV
  unit tests passed. Django system checks passed and no migrations were
  detected. Backend coverage was not remeasured.

Provider faults and browser weather responses are deterministic test
fixtures; these tests do not establish live provider uptime. Chromium and
Firefox were not rerun for this revision.

## CSS and JavaScript Verification — 2026-10-24

Verified working tree on branch `fix/fix-css-and-javascript`, based on
`fix/fix-ajax`.

- Complete installed Google Chrome suite: 61/61 passed with `--retries=0`
  against a disposable database. Spawned services stopped successfully.
  Chromium and Firefox were not rerun for this change.
- Eight new cases in `e2e/frontend-structure.spec.js` also passed in a
  targeted run. Four verify named filters, table headers/cells and column
  alignment at 1280 and 1440 pixels; four verify focus containment,
  Shift+Tab/Tab wrapping, Escape and focus restoration for the extracted
  team, player, account and manager-appointment dialogs.
- Screenshots were generated for all four tables at both desktop widths;
  team/player at 1280, account at 1440 and audit at 1280 were visually
  inspected. Existing horizontal table scrolling is retained.
- Prettier check, ESLint, production build and all four CSV unit tests
  passed. `git diff --check` passed.
- A comparison with Prettier applied to the branch base confirmed that
  36 existing source files, including all four CSS files, contain only
  formatter output. Structural/accessibility edits affect five existing
  pages and four new dialog components.
- Backend source/schema are unchanged. Backend tests and coverage were
  not rerun for this frontend-only revision.

The existing full-suite CRUD, validation, retry and session cases exercise
the dialogs after extraction. These browser checks do not constitute a
complete screen-reader audit or mobile-device verification.

## AJAX Refresh Verification — 2026-10-24

Verified working tree on branch `fix/fix-ajax`.

- Added 13 browser regression cases in `e2e/ajax-refresh.spec.js`.
  Targeted Chrome execution passed all 13 with `--retries=0`.
- Complete installed Google Chrome suite: 53/53 passed with `--retries=0`
  against a disposable database. Spawned services stopped successfully.
  Chromium and Firefox were not rerun for this change.
- Team, player, account and announcement creation are tested against both
  server and network failures during the subsequent list GET. Each case
  checks the success notice, closed form, stale-data warning, disabled
  mutation controls, retry during a continuing outage, recovery and a
  single POST with no main-frame navigation.
- Manager signing covers both read-failure types while retaining the
  visible roster. Manager withdrawal checks backend state after the
  completed write and recovers the appointment display without a repeat
  POST. Temporary appointment changes are restored by the test.
- Manager-option tests verify no refetch during team filtering/paging,
  refresh after assignment/withdrawal, removal and restoration of eligible
  manager options, and retrying a failed manager read without repeating a
  successful team read.
- Frontend ESLint, production build and all four existing CSV unit tests
  passed.
- All 290 backend tests passed. Backend source/schema are unchanged;
  backend coverage was not remeasured for this frontend change.

These tests use a disposable database; read outages are simulated through
browser interception and write requests reach the real backend. Existing
initial-load and roster-retry cases remain part of the browser suite.
Older verification records below apply to their stated revisions.

## Administrator Panel Verification — 2026-10-24

Verified working tree on branch `fix/fix-admin-panel`.

- All 290 backend tests passed, including eight new audit transaction
  cases covering player/announcement CRUD, account creation/deactivation,
  team lifecycle changes, manager assign/replace/withdraw, a caught audit
  integrity error, and successful mutation plus audit insertion.
- Combined application line/branch coverage: 99% (1901 statements and
  388 branches, excluding tests and migration source). The existing one
  missed statement and partial branch remain in `core/services.py`.
- Audit fault injection writes an audit row and then raises an exception;
  snapshots verify rollback of both business and audit rows, lineup
  cleanup, appointments and token/session changes.
- Existing deterministic account/team conflict tests inject the rival
  record after field validation and before the mutation transaction.
  Their original field-error and preservation assertions remain intact.
  These are simulated competing writes, not additional concurrency tests.
- Four CSV unit tests passed using `npm run test:unit`, covering formula
  prefixes, whitespace/control prefixes, CSV quoting, Unicode and CRLF rows.
- Frontend ESLint and production build passed. Django system checks
  passed; no migration changes were detected.
- Three targeted Chrome cases passed: real registration/filtering/editing
  with a team beyond the first 100 options; later-page failure and retry;
  and audit-page CSV download with formula-like and quoted actor names.
- Complete installed Google Chrome suite: 40/40 passed with `--retries=0`.
  Spawned services stopped successfully. Chromium and Firefox were not
  rerun for this change.
- The pagination browser test creates and cleans up 101 teams in the
  disposable test database. Ordinary player filtering does not refetch
  the complete team-option list.

Backend schema and role boundaries are unchanged. CSV tests check the
generated text and downloaded file; no spreadsheet application was driven
as part of these tests. Older records below apply to their stated revisions.

## Authentication Session Recovery Verification — 2026-10-23

Verified working tree on branch
`fix/fix-user-authentication-and-management`.

- Frontend ESLint and production build passed.
- All 282 backend tests passed; backend source and database schema were
  unchanged in this revision. This run did not remeasure backend coverage.
- Complete installed Google Chrome suite: 37/37 passed with `--retries=0`
  against a disposable database. Spawned services stopped successfully.
- Fourteen new browser regression cases in `e2e/auth-session.spec.js`
  cover supporter, manager and administrator session checks during network
  and server outages, retries while an outage continues, recovery, and
  confirmed expiry redirecting to the correct login entry point.
- Additional cases verify unavailable refresh/CSRF services, real backend
  refresh recovery from an invalid access cookie, profile updates without
  a follow-up identity GET, and an old identity response arriving after a
  completed login.
- Network/server error cases use browser interception; the profile-save
  and token-refresh success cases also verify real backend responses.
- Chromium and Firefox were not rerun for this change.

Profile save uses the backend PATCH response to update the shared user.
Unconfirmed session checks show a retryable error before protected content
mounts. Existing logout-failure tests remain in the complete suite and
verify that failed logout does not prematurely discard frontend identity.
Older records below apply to their stated branches/revisions.

## Database Read-Query Verification — 2026-10-23

Verified working tree on branch `fix/fix-database-and-data-model`.

- Added nine query-budget regression tests in
  `core/test/test_read_query_efficiency.py`; all passed.
- The new tests reproduce the old per-record query growth and verify
  bounded reads after using the shared team/player/lineup query helpers.
- All 282 backend tests passed. Combined application line/branch coverage:
  99% (1890 statements and 388 branches, excluding tests and migration
  source). The existing one missed statement and partial branch remain in
  `core/services.py`.
- Django system checks passed; no migration changes were detected.
- Installed Google Chrome: all 23 browser tests passed with `--retries=0`
  against a disposable database; spawned services stopped successfully.
  Chromium and Firefox were not rerun for this change.

Measured query counts for fixtures with up to five starting players:

| Endpoint/scenario | Before | After |
| --- | --- | --- |
| Anonymous team detail, 1 / 10 / 30 players | 6 / 19 / 39 | 3 / 3 / 3 |
| Authenticated team detail, 1 / 10 / 30 players | 7 / 20 / 40 | 4 / 4 / 4 |
| Manager roster, 1 / 10 / 30 players | 8 / 12 / 12 | 6 / 6 / 6 |
| Administrator player directory, page sizes 5 / 30 | 3 / 3 | 2 / 2 |
| Administrator team directory, 30 teams | 32 | 3 |

Authenticated measurements supply the user with DRF `force_authenticate`,
so they exclude JWT/session credential verification work. The manager
budget includes its profile permission lookup. Counts are regression
budgets for these SQLite fixtures, not latency benchmarks. Tests also
check response content: complete rosters, nested lineup players, empty
teams, free agents, non-active player statuses, distinct aggregate counts,
pagination and favourite flags belonging to the current viewer. The
administrator dashboard has a fixed 12-query budget for 1, 6 and 30 teams.

This change does not alter database tables, constraints, API response
fields or write operations. Earlier records below describe their own
revisions.

## Backend Structure Refactor Verification — 2026-10-23

Verified working tree on branch `fix/fix-django-backend-structure`.

- All 273 backend tests passed after splitting API views and serializers
  into business-specific packages and extracting shared HTTP, audit,
  pagination and read-query helpers.
- Combined application line/branch coverage: 99% (1881 statements and
  388 branches; one missed statement and one partial branch in
  `core/services.py`). Tests and migration source were excluded.
- Django system checks passed; no migration changes were detected.
- The 19 core and 13 administrator route patterns, endpoint class names
  and route names were compared with the pre-refactor version and matched.
- Installed Google Chrome: all 23 browser tests passed with `--retries=0`
  against a disposable database. Spawned services stopped successfully.
- Chromium and Firefox were not verified in this run because their
  Playwright browser executables were unavailable on this machine.
- The existing `/services/` Django template test passed as part of the
  backend suite. Main application pages continue to use React/JSON.

Only dependency patch/import targets changed in the existing regression
tests; their behavioural assertions were retained. No frontend source or
database schema changed. Older verification below describes its stated
revisions and should not be treated as fresh cross-browser evidence for
this refactor.

## Historical Verification Before the Backend Structure Refactor

This document distinguishes executed verification results from commands,
historical records and checks still required before release.

Backend and browser verification were performed on different revisions.
Their successful results must not be presented as one combined release
verification.

### Backend Verification

Backend implementation revision: `04220d7`.

The backend source in documentation revision `a964a75` was unchanged
from that implementation. The later commit updated README documentation.

Recorded results:

- Django system checks passed.
- Migration drift checks detected no changes.
- Default Django test discovery found 269 tests.
- Backend result: 269/269 passed.
- Combined application line/branch coverage was 99%.
- The measured source contained 1722 statements and 390 branches.
- One statement and one partial branch remained uncovered.
- Coverage included `core` and `administration_panel`.
- Test files and migration source were excluded from the coverage
  denominator.
- The 85% coverage gate passed.
- `pip check` reported no broken requirements.

The suite includes regression tests for:

- Legacy manager IDs outside the supported range.
- Email conflicts during registration, administrator account creation
  and supporter profile updates.
- Legacy manager ID conflicts during manager creation.
- Team slug and local-name/team-name conflicts.
- Transaction rollback and preservation of relevant state after rejected
  requests.

### Frontend and Browser Verification

The corrected weather retry test and its verification record are in
revision `7ed3b01`.

Recorded results:

- Frontend ESLint passed.
- Frontend production build passed.

| Verification scope | Result |
| --- | --- |
| Targeted weather retry test: Chromium, five repetitions | 5/5 passed |
| Targeted weather retry test: Firefox, five repetitions | 5/5 passed |
| Targeted weather retry test: Google Chrome, five repetitions | 5/5 passed |
| Complete Chromium suite | 15/15 passed |
| Complete Firefox suite | 15/15 passed |
| Complete Google Chrome suite | 15/15 passed |

The default complete browser run therefore passed 30 tests across
Chromium and Firefox. The separate installed Google Chrome run passed
15 tests.

All these browser verification runs used `--retries=0`.
The spawned browser-test services stopped successfully.

The supplied logs did not capture browser binary versions.
Historical browser version numbers must not be attributed to these runs.

### Interpretation and Release Scope

Results below this summary retain their original historical scope.
For example, 249 passing backend tests describes the earlier business-ID
validation baseline, not the latest 269-test suite.

Before release, assemble the intended changes in one revision and verify
that revision. Separate successful branch records do not establish that
an untested combined revision has passed.

Production checks, Docker execution and dependency vulnerability scans
were not rerun as part of the latest checks summarized above. Historical
results for those checks retain their original dates and scope.

Coverage and passing tests describe the executed scenarios and measured
source scope. They do not prove that every possible input is handled,
that no security defects remain, or that a particular grade is guaranteed.

A separate audit identified a spreadsheet formula-injection risk in
administrator audit CSV exports. The passing tests listed here do not
establish that this risk has been fixed. CSV output handling and its
regression tests require separate verification.

## Historical Dependency-Upgrade Verification — 2026-10-15

Dependency-upgrade verification was completed on 2026-10-15.

The results in this section are historical. They are superseded by the
revision-scoped results in the latest verification summary where the
same component has subsequently been checked.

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
- `pip-audit -r requirements.txt`: no known vulnerabilities found at
  the time of that scan.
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
- `npm audit`: zero known vulnerabilities at scan time.
- `npm audit --omit=dev`: zero known vulnerabilities at scan time.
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

## Historical Discovery and Browser Verification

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

Historical frontend lint/build, production-configuration and manual
database-migration results must be read with their original dates
and scope.

Production checks, Docker execution and the historical manual
application-database upgrade were not rerun as part of the
2026-10-15 dependency verification.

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

The latest recorded suite contains 269 backend tests. Future changes may
alter the count; record the number actually discovered and executed
rather than changing historical results to match a new total.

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
  stale-cache fallback and safe failure without cached data.
- Cookie JWT and CSRF enforcement.
- Token rotation and refresh-token blacklisting.
- Login lockout and shared throttle configuration.
- Administrator create, update, delete, filtering, self-protection
  and audit paths.
- Archived-team, released-player and unassigned-manager edge cases.
- Acceptance scenarios mapped to the team's 28 Assignment 1 functional
  requirements, including success, rejection and unchanged-state checks.
- Fixed reference rows, foreign keys, integer domains, SQL ranges
  and appointment-pair constraints.
- Logout revocation of access and rotated refresh tokens,
  independent sessions and account deactivation.
- Complete rosters including released players, unassigned-only
  team claims and idempotent favourites.
- Atomic manager replacement and rollback following failed
  player/slot cleanup.
- Historical-schema upgrades in disposable subprocess databases,
  invalid-data refusal, reverse/reapply behaviour and reference-data
  restoration after flush.
- Simultaneous SQLite writes for competing appointments,
  slot conflicts and refresh/logout races.
- Shared weather-refresh leases, expiry, ownership checks,
  failure cooldown and independent-process cache coordination.
- Strict login credential validation.
- Username normalization and uniqueness conflicts.
- Non-object request-body rejection at action endpoints.
- Business ID type, range and conversion boundaries.
- Legacy manager ID range validation.
- Email, legacy manager ID and team identity save-time conflicts.

The existence of a test category does not establish exhaustive coverage
of every possible scenario within that category.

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
Scan results must be recorded with the date and dependency revision
actually checked.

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
python scripts/run_e2e.py --retries=0
```

At the latest verified browser revision, the default configuration runs
15 tests in Chromium and 15 in Firefox: 30 tests in total.

The explicit `--retries=0` option prevents automatic retries from
concealing an initial failure.

### Google Chrome

With desktop Google Chrome installed, run from the repository root:

```bash
python scripts/run_e2e.py --retries=0 --config=playwright.chrome.config.js
```

At the latest verified browser revision, this configuration runs the
same 15 tests using the installed Google Chrome executable.

Run the default and Chrome commands separately when collecting complete
results, so a failure in one command does not prevent the other browser
configuration from being checked.

Chrome results are written to:

- `frontend/playwright-chrome-report/`
- `frontend/test-results-chrome/`

The separate directories preserve the default browser-run results.

### Repeated Weather Retry Verification

From the repository root:

```bash
python scripts/run_e2e.py platform.spec.js --grep "weather failure can be retried" --repeat-each=5 --retries=0
```

This runs the selected test five times in Chromium and five times in
Firefox: 10 executions.

Run the installed Chrome configuration separately:

```bash
python scripts/run_e2e.py platform.spec.js --grep "weather failure can be retried" --repeat-each=5 --retries=0 --config=playwright.chrome.config.js
```

This runs the selected test five times in Google Chrome.

Repeated passes provide evidence for those executions; they do not prove
that a test can never fail.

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

At the latest verified browser revision, each browser runs these
15 test cases:

1. Supporter logout recovery after a network failure.
2. Supporter logout recovery after a server failure.
3. Administrator logout recovery after a network failure.
4. Administrator logout recovery after a server failure.
5. Public team discovery and weather presentation.
6. Legacy manager authentication and roster access.
7. Independent administrator login and control-centre access.
8. Homepage API failure feedback and retry.
9. Weather failure, continued failure and recovery without reloading
   the homepage.
10. Keyboard-accessible announcement modal and administrator CRUD.
11. Manager roster recovery after a server failure.
12. Manager roster recovery after a network failure.
13. Supporter registration, profile editing, archived favourites
    and logout.
14. Manager claims, complete rosters, empty-slot selection
    and appointment expiry.
15. Account viewing/editing/activation and team
    creation/editing/assignment/replacement/withdrawal.

Failure screenshots, traces and HTML reports are generated under
ignored frontend result directories.

Browser test totals describe test cases executed per configured project.
They are not counts of SRS requirements or independently assessed
application features.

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

Historical clean audit results must not be described as a fresh scan
of a later dependency revision.

## Manual Release Checklist

The following checklist describes checks to perform. Its presence does
not mean every item was rerun in the latest recorded verification.

1. Register a new supporter and refresh the browser; the session
   should survive.
2. Search for `Eels`, add the team to favourites and confirm it
   appears on `/dashboard`.
3. Log in as manager `12345`; return an occupied slot to the waiting
   list and assign an ACTIVE waiting player to the empty slot.
4. Confirm occupied-slot replacement is rejected without changing
   the existing lineup.
5. Remove a slot assignment and confirm the player still exists.
6. Log in at `/control/login`, change a team status and inspect
   `/control/audit`.
7. Publish an announcement and confirm public homepage visibility.
8. Open XML and SOAP endpoints and check their content types.
9. Verify the combined development launcher starts both services,
   detects occupied ports and cleans up after Ctrl+C.
10. Run `python manage.py check --deploy` with explicit production
    environment settings if validating that configuration.
11. Inspect exported audit CSV data, including formula-like user input,
    before claiming spreadsheet-export safety.

Use [SRS_IMPLEMENTATION.md](SRS_IMPLEMENTATION.md) to map the
28 requirements, including rejection behaviour.

The submitted video, report, technical interview and genuine
repository collaboration evidence must also satisfy the course
instructions.

## Historical Login Input Validation Verification — 2026-10-15

Both login endpoints validate credential types and lengths before
authentication. Username lookup follows Django's normalization rules.

Recorded results for this stage:

- Added 12 login boundary regression tests; all passed.
- Full backend suite: 160/160 passed.
- Scoped line/branch coverage: 100%, covering 1546 statements and
  340 branches in `core` and `administration_panel`, excluding tests
  and migration source.
- Chromium 8/8, Firefox 8/8, Google Chrome 8/8 passed.
- Browser-test services stopped successfully after both runs.

This historical stage covered login input validation. Logout failure
feedback and later weather changes were verified separately.

## Historical Logout Failure Feedback Verification — 2026-10-15

Logout failure and retry behaviour was verified for supporter and
administrator accounts.

- Network and server failures display an error and allow another attempt.
- Failed logout requests preserve the authenticated session.
- Retrying successfully logs the user out.
- Reloading after successful logout preserves the signed-out state.
- Frontend lint and production build passed.
- Targeted logout tests: 8/8 passed across Chromium and Firefox.
- Full browser regression: Chromium 12/12, Firefox 12/12
  and installed Google Chrome 12/12 passed.
- Both full browser runs stopped their spawned services.

The targeted logout tests are included in the full regression totals.
Backend unit tests were not rerun as part of this frontend change.

## Historical Weather Response Validation Verification — 2026-10-15

Weather provider responses are validated before being cached.

- Invalid response structures, numeric values, timestamps and display
  units are rejected through `ExternalWeatherError`.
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

Concurrent weather cache refresh coordination was verified separately.

## Historical Weather Cache Concurrency Verification — 2026-10-15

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
- Migration `core.0004_external_api` applied successfully.
- Browser regression: Chromium 12/12, Firefox 12/12 and Google
  Chrome 12/12 passed.
- Spawned browser-test services stopped successfully.

Lease expiry allows recovery from an abandoned refresh. If an original
worker continues beyond its lease, provider requests may overlap;
expired ownership prevents its result from overwriting newer data.

## Historical Team Slug Validation Verification — 2026-10-15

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

## Historical Username Normalization Verification — 2026-10-15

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

## Historical Request Body Structure Verification — 2026-10-15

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
This stage validated top-level structure; ID parsing was addressed
separately.

## Historical Business ID Validation — 249-Test Baseline

This section records the earlier business-ID validation stage associated
with revision `0f604ce`. The 249-test result below was valid for that
stage. It is superseded by the 269-test backend record in the latest
verification summary.

Added shared positive-integer validation for manager team assignment,
administrator manager assignment, manager lineup selection and the
administrator player-directory team filter.

The validator rejects booleans, floats, null values, containers,
non-ASCII digits, non-positive values, excessively long numeric strings
and values outside the supported database ID range. Lineup slot numbers
are restricted to 1–5.

Empty team filters remain optional. Invalid non-empty team filters return
HTTP 400. Valid IDs for missing resources preserve each endpoint's
existing response behaviour.

Regression tests cover invalid inputs, valid integer and string IDs,
appointment replacement, withdrawal without a team ID, lineup selection,
cross-team player rejection, permissions and unchanged database state
after rejected requests.

Recorded results for this stage:

- All 249 backend tests passed.
- The 85% coverage gate passed.
- Django system checks passed.
- No migration changes were detected.
- Chromium and Firefox browser checks: 24 passed.
- Google Chrome browser checks: 12 passed.

## Historical Manager Roster Retry Verification

This section records the earlier roster-retry verification stage.
Its browser totals precede the later weather retry test correction.
See the latest verification summary for the newer browser results.

Fixed the roster error-page retry callback so that React click events
are not passed to Axios as an `AbortSignal`.

Initial page loading retains `AbortController` cancellation.

Added browser regression tests for HTTP 503 and network failures.
Each scenario verifies the initial error state, another request during
a continuing outage and successful roster recovery after the outage
ends. Successful recovery displays the roster and removes the retry UI.

Recorded results for this stage:

- Frontend lint passed.
- Frontend production build passed.
- Targeted Chromium/Firefox tests: 4 passed.
- Targeted Google Chrome tests: 2 passed.
- Complete Chromium/Firefox suite: 28 passed.
- Complete Google Chrome suite: 14 passed.

## Save-Time Conflict Verification

Implementation revision: `04220d7`.

Regression tests:
[Save-time conflict tests](../backend/core/test/test_save_time_conflicts.py).

The verification covers:

- Legacy manager IDs above the supported maximum return field-level
  HTTP 400 responses.
- Email conflicts during registration, administrator account creation
  and profile updates return controlled validation errors.
- Legacy manager ID conflicts during manager creation return controlled
  validation errors.
- Team local-name/team-name conflicts are handled separately from slug
  conflicts.
- Rejected requests preserve relevant account, team, appointment,
  session and audit state in the scenarios tested.
- Failed manager creation does not leave an orphan account.
- Unrelated database errors are not mislabeled as known uniqueness
  conflicts.

Conflict scenarios deterministically insert competing records between
validation and saving. Some tests bypass the initial recheck to exercise
real SQL uniqueness failures and post-rollback handling.

These are deterministic conflict tests, not multi-process load tests.

Recorded backend verification:

- All 269 backend tests passed.
- Combined application line/branch coverage: 99%.
- Measured source: 1722 statements and 390 branches.
- The 85% coverage gate passed.
- Django system checks passed.
- No migration changes were detected.

Coverage excludes test files and migration source.

## Weather Retry Test Verification

Verified browser revision: `7ed3b01`.

Replaced request-count-based weather failure simulation with an explicit
outage state. Initial requests remain unsuccessful until the test
deliberately enables recovery.

The test verifies:

- The initial unavailable state.
- Another HTTP request when retrying during a continuing outage.
- A usable retry button after another failure.
- Successful weather rendering after recovery.
- No main-frame navigation during retries.

Application code and React StrictMode were unchanged by this test fix.

Recorded verification:

- Frontend lint passed.
- Frontend production build passed.
- Targeted Chromium/Firefox tests, repeated five times per browser:
  10 passed.
- Targeted Google Chrome tests, repeated five times: 5 passed.
- Complete Chromium/Firefox suite: 30 passed.
- Complete Google Chrome suite: 15 passed.
- All browser verification used `--retries=0`.
- Spawned test services stopped successfully.
