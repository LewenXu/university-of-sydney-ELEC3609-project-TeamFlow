# Architecture

## System shape

```text
Browser
  ├─ React public platform
  ├─ React manager workspace
  └─ React administrator control panel
             │ Axios / JSON / HttpOnly JWT
             ▼
Django REST Framework
  ├─ Authentication + role permissions
  ├─ Public and member APIs
  ├─ Manager transaction services
  ├─ Administration APIs + audit
  ├─ XML / SOAP interoperability
  └─ Open-Meteo adapter + bounded validation/fallback
             │ Django ORM
             ▼
SQLite (local/demo, immediate write transactions)
```

## Presentation layer

The React SPA is split by user intent instead of sharing one overloaded screen:

- `pages/public`: landing, discovery, club profile, auth, favourites and profile;
- `pages/manager`: operational dashboard, roster/lineup and team assignment;
- `pages/admin`: independent control centre, not a restyled supporter page;
- `components/RouteGuards.jsx`: authentication and role boundaries;
- `api/client.js`: AJAX client, CSRF bootstrap and single-flight token refresh.

The manager and administrator shells are intentionally distinct. An administrator cannot authenticate through the public login API.

### Route loading and public directory state

`App.jsx` declares the 18 page modules through `React.lazy`. Layouts and
role guards remain in the entry bundle. Each page uses the shared
`RoutePage` suspense boundary inside its layout and, for protected pages,
inside its role guard. The boundary is keyed by pathname so a newly opened
page displays a loader while its module is pending, retaining surrounding
navigation. Module-load failures reach the existing application error
boundary, whose retry reloads the application. Backend permissions remain
the authority for data access.

`hooks/useTeamDirectory.js` owns the public directory request lifecycle;
`ExploreTeams.jsx` owns the input and presentation. Non-empty searches are
debounced by 220 ms. Changing the query cancels its previous timer/request,
and an aborted response cannot publish results. State records both the
query and refresh revision: a new query immediately hides mismatched data,
while a refresh can keep results belonging to that same query.

Search failure, successful empty results and refresh failure have separate
UI states. A failed new search shows a retry rather than a no-results
message. A failed refresh retains matching cards with a stale-data warning.
Retry repeats the current query without navigating. This hook does not
introduce a cross-page cache or a new dependency.

### AJAX loading and post-write refresh

`useApiResource` exposes separate operations for initial/retry loading and
post-write refresh. Initial load failures retain the existing full-page
error/retry flow. A failed post-write refresh keeps the last successful
payload and reports a separate `refreshError`, preserving the confirmed
mutation-success notice.

Administrator teams, players, accounts and announcements, plus manager
roster and appointment screens, display a shared refresh warning. The
warning labels displayed data as potentially out of date; mutation
controls are disabled while loading or until a successful read replaces
the stale snapshot. Its refresh button repeats only reads, never the
completed create/update/delete/appointment operation. These read failures
do not get reported as failed writes or reopen a submitted form.

Team rows and manager options load independently. Filtering or paging
teams reloads only team rows. Assignment/replacement/withdrawal, removal
of a managed team, and a managed team's non-ACTIVE transition refresh both
resources. A failed dependency can be retried without refetching the
resource that already succeeded. Player team options are likewise loaded
independently using the complete paginated loader introduced earlier.

Manager roster reads now use the same cancellation and retry helper;
HTTP 409 still represents the existing no-active-team state. Public and
read-only pages retain their existing initial-load error handling.

## Backend modules and responsibilities

The API modules are grouped by business area. URL files import endpoint
classes from those modules directly, while package-level exports preserve
existing public Python imports.

| Module | Responsibility |
| --- | --- |
| `core/views/auth.py` | Registration, public login, logout, refresh and current-user HTTP endpoints |
| `core/views/public.py` | Public homepage, team discovery, team details and announcements |
| `core/views/favourites.py` | Supporter favourite endpoints |
| `core/views/managers.py` | Manager dashboard, appointments and roster endpoints |
| `core/views/system.py` | CSRF bootstrap, health and weather endpoints |
| `administration_panel/views/` | Separate auth, dashboard, users, teams, managers, players, announcements and audit endpoints |
| `core/serializers/` | Business-specific input validation and response representations; reusable fields in `fields.py` |
| `core/queries.py` | Serializer-oriented team, player and lineup reads with counts and viewer-specific favourite prefetching |
| `core/api/errors.py` | Shared conversion of expected Django validation errors into HTTP 400 responses |
| `core/api/auth.py` | Login timestamp, user response and cookie issuance after endpoint-specific role checks |
| `administration_panel/pagination.py` | Bounded pagination for administrator lists |
| `core/audit.py` | Actor/IP resolution and application audit recording |
| `core/auth_utils.py` | Credential lookup, account lockout, token rotation and session revocation |

Views own HTTP permissions, orchestration and responses. Serializers own
the input/output contract, including field validation and save-time
uniqueness conflict reporting. `LeagueService` owns the multi-entity manager
and roster operations. Models, querysets and database constraints provide
the underlying integrity protections, including changes initiated outside
an API endpoint. Serializers retain atomic persistence for their writes;
this is not a claim that all persistence or business rules live in services.

## Application and domain layer

`core/services.py` coordinates manager appointments and roster operations:

- one manager ↔ at most one team;
- one team ↔ at most one manager;
- exactly five addressable active slots;
- active player must belong to the same team;
- returning a player to the waitlist removes only the slot;
- assigned managers cannot directly claim another team, and allocation conflicts preserve the existing lineup;
- administrator replacement removes and establishes appointments in one transaction;
- assignment operations use `transaction.atomic`; SQLite uses `BEGIN IMMEDIATE` with a bounded lock timeout, and row locks are requested where supported.

Non-ACTIVE team transitions clear the manager and appointment timestamp in
the model/queryset lifecycle. Player changes similarly remove incompatible
lineup slots. These integrity hooks remain in models so direct ORM writes
receive the same protection. React presents these rules and backend errors;
the backend remains authoritative.

## Django templates and the React API

The application uses a hybrid presentation architecture:

- `/services/` follows Django's server-rendered MVT path:
  URL routing → `ServiceIndexView` → ORM counts →
  `templates/core/service_index.html` → HTML.
- Main user workflows use React and JSON:
  React → API request → DRF view → serializers/services/ORM → JSON → React.

`core/template_views.py` supplies live database counts to the Django
template, which links to the league XML and SOAP feeds. Its stylesheet is
served through Django static files. Backend template tests verify the
template selection, counts and links. React components and DRF serializers
are not Django templates; the API endpoints do not render their JSON
through the Django template engine.

## Persistence layer

Django ORM is the primary persistence abstraction. The schema is versioned by migrations, while database constraints protect invariants even if a future client bypasses the current React UI.

Core entities:

- `CustomUser`, `ManagerProfile`;
- `Team`, `Player`, `ActiveSlot`, `Favourite`;
- `PositionType`, `PlayerStatus`: fixed SMALLINT reference keys, protected from deletion;
- `Announcement`, `AuditLog` as optional extensions.
- `ExternalApiSnapshot` for durable weather cache and stale-provider fallback.

The eight SRS business tables use integer role/team state codes and actual Player reference FKs. SQL constraints enforce legal domains, founded years, jerseys, slot ranges, unique pairs and the team/appointment-time null relationship. Cross-row lifecycle changes are atomic in model/services, including player status/team changes and team deletion. Migration `0003_srs_reference_schema` converts existing data without recreating users/teams/players, and refuses invalid legacy values instead of discarding them.

SQLite is the configured database. File-backed concurrent acceptance tests verify competing appointments, slot allocation, refresh/logout, and refresh replay using independent connections. The write timeout is 20 seconds; this configuration serves local assessment and demo use.

### Read-query preparation

`core/queries.py` groups loading strategies by response representation:

| Query function | Prepared representation | Used by |
| --- | --- | --- |
| `team_queryset(user)` | `TeamSerializer`: manager/user, distinct player and lineup counts, viewer favourites | Public discovery/favourites, manager screens, administrator team reads and dashboard |
| `player_directory_queryset()` | `PlayerSerializer`: nullable team and reverse one-to-one active slot | Administrator player directory, manager roster, nested team detail players |
| `active_slot_queryset()` | `ActiveSlotSerializer` and its nested player: player team and active slot | Team detail and manager lineup |
| `team_detail_queryset(user)` | `TeamDetailSerializer`: team card plus both player and lineup collections | Public team detail |

Views apply visibility, resource filters and pagination to these querysets;
the helpers do not accept HTTP requests or change permissions. Player
position and status are represented using their stored foreign-key IDs,
so their reference rows do not need unconditional joins. Nullable teams
and slots use outer joins, preserving free agents and waitlisted players.

The complete roster and lineup are separate nested serialization paths.
Both are prepared explicitly to avoid per-player relation lookups. Query
budget regression tests cover growing rosters, pagination, team counts,
empty teams, free agents and viewer-specific favourite flags. Database
tables, constraints and migrations are unchanged by this optimization.

## Interoperability

| Format | Endpoint | Purpose |
| --- | --- | --- |
| JSON / AJAX | `/api/...` | React and third-party REST clients |
| XML | `/services/league.xml` | Simple machine-readable league snapshot |
| SOAP XML | `/services/league.soap` | SOAP Envelope interoperability example |

XML is generated from the same ORM records as JSON, preventing separate data truth.

## External API boundary

`core/external_api.py` is the only component that calls Open-Meteo. It uses a fixed HTTPS endpoint and Sydney coordinates, a short configurable timeout, a 64 KiB response limit, explicit field/type validation, and no user-controlled URL. A fresh `ExternalApiSnapshot` avoids duplicate calls. If a refresh fails, the API returns the last valid snapshot with `stale: true`; when no valid snapshot exists it returns a safe `available: false` payload, so the public homepage remains functional. Provider attribution is returned to the React client.

## Security model

- passwords use Django's adaptive password hashers;
- access and refresh JWTs are stored in HttpOnly, SameSite cookies;
- each login has a revocable session anchor stored in the existing SimpleJWT token tables; logout invalidates access and refresh JWTs immediately, while refresh rotation keeps the same anchor;
- account deactivation revokes all its sessions and reactivation does not restore old JWTs;
- unsafe cookie-authenticated requests enforce Django CSRF checks;
- public, manager and administrator APIs use separate permissions;
- repeated failed login attempts are updated transactionally and cause a 15-minute account lock;
- DRF throttles login and registration attempts through a shared file cache across Gunicorn workers;
- administrator changes produce `AuditLog` records;
- website administrators manage supporter/manager accounts; administrator provisioning and infrastructure configuration remain outside the web panel;
- production startup rejects debug mode, placeholder secrets, missing hosts/origins, insecure cookies, disabled HTTPS redirect, and disabled HSTS;
- security headers and Nginx CSP are supplied.

### Frontend session verification

`AuthContext` distinguishes a confirmed signed-out result from an
unavailable session check. CSRF bootstrap runs before identity lookup so
an expired access token can safely use the existing cookie refresh flow.

| Verification result | Frontend behaviour |
| --- | --- |
| Identity lookup succeeds | Store the backend user and allow role checks |
| HTTP 401 remains after refresh handling | Clear the user and redirect to the appropriate login entry |
| Network failure, server error or unavailable refresh/bootstrap | Keep any existing user state; show a retryable session-check error instead of treating it as logout |
| Session check is still pending | Show the session loader before mounting protected content |

All route guards share the loading/error gate, then apply their existing
role checks. Retry repeats CSRF bootstrap and identity lookup. Successful
login, registration, logout and profile updates invalidate older identity
checks; cancelled or superseded responses cannot replace newer state.

Profile updates use the user representation returned by `PATCH /api/auth/me/`
to update the context directly, avoiding an unnecessary follow-up identity
GET. Failed saves preserve the form and existing identity. Backend
credential validation, permissions, session revocation and token rotation
remain the authority for access; the frontend state handling does not
change those backend rules. Public and administrator login endpoints
already share `core/api/auth.py` for login completion while keeping their
separate role checks and entry points.

### Administrator resource integrity

User, team, player, announcement and manager-appointment mutations include
their audit insertion in the same database transaction. A failed audit
write rolls back the resource change and dependent lifecycle writes, such
as lineup cleanup, manager replacement and account-session revocation.
Appointment error translation runs outside its atomic block, so a handled
integrity error cannot accidentally commit the preceding appointment.
Account/team creation validates input before opening the write transaction;
save-time conflict checks remain inside the serializer's transaction.

The player editor loads all pages of the administrator team directory via
`api/admin.js`. Options are loaded independently of player filters and are
published only after every page succeeds. A failed later page presents a
retry instead of a partial selection list. The existing backend permission
boundary and pagination limits remain unchanged.

Audit CSV export uses the administrator-only `GET /api/admin/audit/export/`
endpoint. The all scope ignores filters; filtered and page scopes share the
list query builder and ordering, with page scope matching list pagination.
It captures the highest
current event ID and streams all records up to that ID in newest-first order.
`administration_panel/audit_csv.py` includes full JSON Details, quoted cells,
escaped quotes, CRLF separators and a UTF-8 BOM for spreadsheet compatibility.
Formula-like cell prefixes receive an apostrophe text prefix. Actors are joined
in the export query to avoid per-row database lookups. The frontend downloads
the response as a Blob, disables duplicate requests, cancels on unmount and
shows a retryable error if the download request fails.

Editable-value snapshots in `core/audit.py` use an explicit field allowlist.
Administrator account/player/team/announcement updates and manager player
updates capture before/after differences under `details.changes` within the
write transaction. Credentials are excluded and unchanged fields are omitted.
The audit table shows compact JSON on one line with an ellipsis and a full-value
hover title. CSV retains the complete stored JSON; legacy events
are preserved without inventing historical values.


### Frontend source organization and accessibility

JavaScript, JSX and CSS under `frontend/src` share the pinned Prettier
configuration in `frontend/.prettierrc.json`. Run `npm run format` to apply
it and `npm run format:check` to verify it. Stylesheets retain their existing
selectors, declaration order and media-query structure; this change formats
them without a visual redesign.

`components/admin/TeamForm.jsx`, `PlayerForm.jsx`, `UserDialog.jsx` and
`ManagerAssignmentDialog.jsx` render the administrator dialogs. Their parent
pages own requests, mutation/refresh state and form values. The dialogs
receive values and callbacks and continue to use `AccessibleModal` for focus
containment, Escape handling and focus restoration. API operations remain in
the parent pages, so extracting markup does not introduce duplicate requests.

The team, player, account and audit lists retain their CSS grid layout and
expose ARIA table, row, columnheader and cell roles. Search and filter controls
have explicit accessible names, including the public club-directory search.
These roles describe tables with interactive controls; they do not introduce
a keyboard-managed ARIA grid.


### Optional weather resilience and observation time

`core/external_api.py` validates persisted snapshots through the same
field/type boundary as incoming provider data. Invalid cache contents are
ignored and replaced only after a valid fetch. HTTP protocol failures,
including truncated response reads, use the existing stale/unavailable
fallback and failure cooldown. Programmer and database errors are not
blanket-caught as provider outages.

Weather responses distinguish `observed_at` (the provider's observation)
from `fetched_at` (local snapshot save time) and `expires_at` (cache TTL).
Naive provider timestamps use Australia/Sydney, matching the outgoing
request, and receive the appropriate daylight-saving offset.

`components/MatchdayWeather.jsx` owns its independent request through
`useApiResource`. It displays the observation in Sydney time, labels stale
conditions, and offers a retry when stale or unavailable. Failed refreshes
retain the previously displayed conditions. Requests are cancelled on
unmount; slow weather does not block home data or club navigation. Retry
respects backend cache/lease/cooldown decisions and cannot force duplicate
upstream calls.


### Manager player CRUD

The complete roster exposes edit/delete controls for every signed player,
including players in the active five. `components/manager/ManagerPlayerForm`
shares signing/editing presentation while `RosterManagement` owns mutation
state and requests. Validation failures retain input and focus their error
inside the dialog. Confirmed writes use the existing preserve-data refresh
flow, so read failure cannot repeat a successful update or delete.

`ManagerPlayerDetailView` scopes reads to the manager's active club.
`ManagerPlayerWriteSerializer` reuses player-field validation and excludes
ownership controls. `LeagueService.update_player` and `delete_player`
recheck the active manager/appointment and lock the current player inside a
transaction. Model lifecycle hooks remove incompatible active slots after
status changes; deletion cascades to the active slot. The view includes its
audit write in the mutation transaction. These edit/delete features extend
the manager tools; Return to waitlist retains its original non-deleting role.


### Administrator account role transitions

`UserDialog` exposes Supporter/Manager choices for creation and additionally
Administrator when editing an existing account. Promotion requests collect a manager ID; existing manager IDs
are displayed read-only. A confirmation explains session revocation and,
when leaving Manager, appointment removal. The existing preserve-data refresh flow
keeps a successful update separate from a failed directory reload.

`AdminUserUpdateSerializer` validates the target role and manager-ID rules,
then rechecks current state under the account lock. Promotion saves the new
role and creates an unassigned manager profile. Leaving Manager locks the assigned
team/profile, removes the profile, and then changes the account role,
respecting model invariants and preserving team/player/lineup records.
All old login sessions are revoked only when the role changes. The existing
view transaction includes audit insertion, so failed audit writes roll back
the role, profile, appointment and session changes together. Website administrator transitions synchronize `is_staff` without granting
superuser access. Non-superuser administrators remain listed and editable.
Before target-account updates, the view locks administrator rows in primary
key order and rechecks the acting account's authority. Self-demotion and
self-deactivation are rejected; superusers remain outside the website panel.


### Backend write boundaries

`LeagueService.update_player()` owns the manager/team/player lock order and
captures before/after values from the locked player. It returns `(player,
changes)`; the manager view performs no private service calls or duplicate
player locking. Its outer transaction keeps the write, slot cleanup and audit
entry atomic.

`AccountService` in `core/account_services.py` owns account role transitions,
manager-profile creation/removal, appointment cleanup and session revocation.
`AdminUserUpdateSerializer` parses and validates HTTP input and translates
Django domain validation errors into DRF errors. The service revalidates against
locked state, enforces its editable-field allowlist and handles manager-ID
conflicts after rolling back its savepoint. Administrator authorization,
self-change protection and last-administrator checks remain in the panel view.

Supporter profile PATCH locks the current account and saves the profile and
its audit entry in one transaction. A failed audit cannot leave a successful
profile write behind a failed HTTP request.
