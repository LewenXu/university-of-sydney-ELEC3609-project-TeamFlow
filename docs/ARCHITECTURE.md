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

## Application and domain layer

Thin DRF views validate transport concerns. Business invariants live in `core/services.py`:

- one manager ↔ at most one team;
- one team ↔ at most one manager;
- exactly five addressable active slots;
- active player must belong to the same team;
- returning a player to the waitlist removes only the slot;
- assigned managers cannot directly claim another team, and allocation conflicts preserve the existing lineup;
- non-ACTIVE team transitions clear the manager and appointment timestamp together;
- administrator replacement removes and establishes appointments in one transaction;
- assignment operations use `transaction.atomic`; SQLite uses `BEGIN IMMEDIATE` with a bounded lock timeout, and row locks are requested where supported.

This avoids putting domain rules in React or duplicating them across API views.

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

## Mapping to the supplied web-application syllabus

The requested final stack is Python/React rather than Java/J2EE or .NET, but it covers the same architectural themes:

| Syllabus concept | TeamFlow implementation | Java / .NET analogue |
| --- | --- | --- |
| Presentation layer | React components and routes | JSP/Razor/Blazor views |
| MVC separation | React views + DRF controllers + ORM models | Servlets/JSP or ASP.NET MVC |
| JDBC / ADO.NET persistence | Django ORM and database driver | JDBC repository / EF Core or ADO.NET |
| Advanced ORM | Django models, relations, migrations, constraints | Hibernate/JPA / Entity Framework |
| AJAX | Axios REST calls | `fetch` to Servlet/Web API |
| XML | ElementTree XML service | JAXB/XML serializer |
| SOAP | SOAP Envelope endpoint | JAX-WS/WCF |

The architectural separation is therefore preserved even though the implementation language follows Postly.
