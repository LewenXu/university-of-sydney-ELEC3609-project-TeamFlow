# API Reference

All JSON endpoints are rooted at `/api`. Browser authentication uses HttpOnly `access_token` and `refresh_token` cookies. Unsafe authenticated requests also send `X-CSRFToken`.

## Authentication

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/csrf/` | Public | Set/read CSRF token |
| POST | `/api/auth/register/` | Public | Create supporter account |
| POST | `/api/auth/login/` | Public, non-admin | Email/username/manager-ID login |
| POST | `/api/admin/auth/login/` | Public, admins only | Independent control-panel login |
| POST | `/api/auth/token/refresh/` | Refresh cookie | Rotate access token |
| GET | `/api/auth/me/` | Authenticated | Read current identity for role routing |
| PATCH | `/api/auth/me/` | Active Supporter | Update own permitted profile fields |
| POST | `/api/auth/logout/` | Current session | Revoke all access/refresh tokens in this login and clear cookies |

Registration requires first/last names, a unique username and email, and matching passwords of at least eight characters. The backend rejects numeric/common passwords and excessive similarity to the submitted identity. Login creates an independent server-side `sid` anchor in the existing SimpleJWT token tables; refresh rotation preserves it. Logout immediately revokes that session while leaving other logins intact. Account deactivation revokes all of the account's login anchors. Old JWTs without `sid` require a new login. Cookie refresh/logout require CSRF; explicit Bearer clients may submit refresh tokens in the JSON body.

## Public/member platform

| Method | Endpoint | Access |
| --- | --- | --- |
| GET | `/api/home/` | Public |
| GET | `/api/weather/` | Public; validated Open-Meteo data with cache metadata |
| GET | `/api/teams/?q=` | Public |
| GET | `/api/teams/{slug}/` | Public |
| GET | `/api/announcements/` | Public |
| GET | `/api/favourites/` | Active Supporter; all saved teams regardless of status |
| POST | `/api/favourites/{team_id}/` | Active Supporter; idempotent add, ACTIVE target only |
| DELETE | `/api/favourites/{team_id}/` | Active Supporter; idempotent removal in any team state |

The legacy `/favourites/{team_id}/toggle/` alias uses the same explicit POST-add / DELETE-remove semantics; repeated POST never removes a relationship. Public home returns every ACTIVE team, and public team detail returns 404 for non-ACTIVE teams.

### Weather response and failure behaviour

`GET /api/weather/` calls Open-Meteo only through Django. A valid fresh
snapshot is reused; a database lease coordinates refreshes and a short
cooldown limits repeated calls after provider failures. Existing snapshots
are validated before serving them. Invalid cache data triggers a refresh
and is never used as fallback.

A successful or stale response includes `available: true`, `current`,
`units`, `location`, provider `attribution`, and the following metadata:

| Field | Meaning |
| --- | --- |
| `observed_at` | Provider observation time as an ISO timestamp with a timezone offset; provider-local timestamps are interpreted in Australia/Sydney, including daylight saving |
| `fetched_at` | Time the last valid snapshot was saved locally |
| `expires_at` | Cache freshness deadline, independent of observation time |
| `cached` | Whether this response reuses a snapshot rather than publishing a newly fetched result |
| `stale` | Whether the snapshot has passed its local cache freshness deadline |

Timeouts, transport/protocol errors and invalid provider data return a
valid old snapshot with `stale: true` when possible. Without usable cache,
the endpoint returns HTTP 200 with `available: false` and a safe message;
it does not expose provider exception details. A user retry is another GET
and respects both the cache and failure cooldown; it does not force an
upstream request or bypass the shared refresh lease.

## Manager workspace

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/manager/dashboard/` | Manager/team metrics and open clubs |
| POST | `/api/manager/team/` | `assign` only while unassigned, or `withdraw` |
| GET | `/api/manager/roster/` | Five slots, waitlist and full roster |
| POST | `/api/manager/players/` | Sign player into waitlist |
| GET | `/api/manager/players/{id}/` | Read an own-team player |
| PATCH | `/api/manager/players/{id}/` | Edit own-team name, position, jersey number or status |
| DELETE | `/api/manager/players/{id}/` | Permanently delete own-team player and its active slot |
| POST | `/api/manager/lineup/` | Allocate ACTIVE own-team player with no slot to an empty slot 1–5 |
| POST | `/api/manager/players/{id}/waitlist/` | Remove slot only; preserve player |

Manager player detail endpoints are restricted to players currently belonging
to the manager's active club. Foreign, unassigned and missing players return
404. PATCH accepts `first_name`, `last_name`, `position`, `jersey_number`
(including null) and `status`; `team`, `team_id` and `id` overrides are rejected.
Status values are ACTIVE, INJURED, SUSPENDED and RELEASED. Changing an active
player to another status removes their active slot while keeping the signed
player. DELETE removes the player record; the existing waitlist operation
only removes their selection. Updates and deletes include audit insertion in
the same transaction and recheck the current appointment before writing.

## Administrator control panel

| Resource | Endpoints |
| --- | --- |
| Dashboard | `GET /api/admin/dashboard/` |
| Users | `GET/POST /api/admin/users/`, `GET/PATCH /api/admin/users/{id}/` (website accounts; excludes superusers) |
| Teams | `GET/POST /api/admin/teams/`, `GET/PATCH/DELETE /api/admin/teams/{id}/` |
| Managers | `GET /api/admin/managers/`, `POST /api/admin/managers/{id}/assignment/` |
| Players | `GET/POST /api/admin/players/`, `PATCH/DELETE /api/admin/players/{id}/` |
| Announcements | `GET/POST /api/admin/announcements/`, `PATCH/DELETE /api/admin/announcements/{id}/` |
| Audit | `GET /api/admin/audit/` |
| Complete audit CSV | `GET /api/admin/audit/export/` |

Account PATCH supports `USER`, `MANAGER` and `ADMIN`. Manager access requires
a unique positive `legacy_manager_id` within the existing login-ID bounds;
new managers start without a team. Existing manager IDs cannot be renamed
here. Leaving Manager deletes the profile/appointment while retaining the
account, favourites, team, players and existing lineup.

Website administrator access uses `role=ADMIN` and `is_staff=True`, without
granting `is_superuser`. Switching away clears the staff flag. Website admins
remain visible/editable in the directory; developer superusers are excluded.
The acting administrator cannot change their own role or deactivate their
own account. Admin account rows are locked in a consistent order and the
acting account's authority is rechecked inside the update transaction.

Role/profile/staff changes, old-session revocation and audit insertion
commit together. Unchanged roles preserve sessions; invalid role/ID input
rejects the entire update. A changed account must sign in again, using the
control-centre login for ADMIN and the public login for USER/MANAGER.
Create account continues to create supporters/managers; Administrator
access is granted by editing an existing account or through trusted setup.

Admin list endpoints support `page`, `page_size` and resource-specific filters. Announcement lists accept `status=DRAFT|PUBLISHED|ARCHIVED`. Creating a manager account requires `legacy_manager_id`. Responses use:

```json
{
  "results": [],
  "count": 0,
  "page": 1,
  "page_size": 10,
  "total_pages": 1,
  "has_next": false,
  "has_previous": false
}
```

Team creation requires `local_name`, `team_name`, `accent_color` and `status`; `slug`, `description`, and `founded_year` are optional. Names are at most 80 characters, identity and slug are unique, colour is `#RRGGBB`, and year is 1800–2100 or null. Non-ACTIVE status clears any manager appointment in the same transaction. Deletion preserves players as free agents.

Manager appointment endpoint body:

```json
{ "action": "replace", "team_id": 1 }
```

`{id}` in the URL is the incoming manager for `assign`/`replace`, and the current manager for `withdraw`. Both assign/replace require an active MANAGER account with no appointment and an ACTIVE team. Assign requires an unowned team; replace requires a current manager and changes both appointments atomically, preserving the original on failure. Withdraw clears both team and appointment timestamp, retaining all accounts/team/player records.

REST continues to return symbolic `USER|MANAGER|ADMIN`, `ACTIVE|INACTIVE|ARCHIVED`, player state names, and position labels. The database stores SMALLINT role/team codes and real protected position/status foreign keys. Player responses include `created_at`; `joined_at` is a read-only compatibility alias.

## XML/SOAP

- `GET /services/league.xml`
- `GET|POST /services/league.soap`

Both are intentionally read-only snapshots.

### Audit CSV and change details

`GET /api/admin/audit/export/` requires an active platform administrator.
Use `scope=all` (default) for every record, `scope=filtered` for all results
matching `q` and `action`, or `scope=page` for one filtered page using `page`
and `page_size` (same defaults, bounds and clamping as the list endpoint).
Filenames are `teamflow-audit-{scope}.csv`. Exports exclude later inserted IDs.

Columns: Timestamp, Actor, Action, Entity, Entity ID, Details (complete JSON),
IP address. UTF-8 with BOM, quoted cells and CRLF separators support desktop
spreadsheets; formula-like values receive a text apostrophe prefix.

New administrator account/player/team/announcement updates and manager player
updates record actual differences as `details.changes`, for example:
`{"changes":{"first_name":{"before":"Old","after":"New"}}}`.
Unchanged values are omitted; an unchanged submission has `"changes": {}`.
The snapshot uses an explicit allowlist and excludes credentials. Older events
retain their original details; missing historical values cannot be recovered.
