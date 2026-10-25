# Assignment 1 Implementation and Acceptance Verification Record

## Scope and Evidence

This document maps the implementation to the 28 functional requirements,
data model, integrity constraints, and interactions described in the team's
submitted `ELEC3609 Assignment 1 (2).pdf` (39-page design report).
The Assignment 2 criteria in `asm2.pdf` are used as the assessment reference.

The Assignment 1 document is the team's submitted design report, not the
official Assignment 1 marking rubric.

Backend tests and coverage were verified on 2026-10-14 after repairing
Django test discovery. These results preceded the subsequent
development-launcher changes.

Browser, frontend static-check, production-configuration, and manual
database-migration results dated 2026-10-08 are historical records.
They must not be interpreted as new verification of the current revision.

This document records implementation and executed verification evidence.
It does not guarantee full marks. The demonstration video, report,
technical interview, and genuine repository collaboration must also
satisfy the course requirements.

## 1. Mapping of the 28 Functional Requirements

In the table below:

- `core` refers to `backend/core`.
- `admin` refers to `backend/administration_panel`.
- Core tests are located in `backend/core/test/`.
- Administrator tests are located in `backend/administration_panel/`.
- React source files are located under `frontend/src/`.

Backend acceptance tests check successful operations, rejected inputs,
permission boundaries, and preservation of state after rejected requests.
Browser-test references identify the corresponding interaction coverage;
their latest recorded execution is historical unless stated otherwise.

| Requirement | Implementation and Acceptance Criteria | Primary Evidence |
| --- | --- | --- |
| FR-PUB-01 | The homepage displays all ACTIVE teams without limiting results to the first four. | `core/views/public.py`; `core/test/test_srs_requirements.py` |
| FR-PUB-02 | Search queries are trimmed and matched case-insensitively against `local_name`, `team_name`, and `description`. An empty query returns all ACTIVE teams. | `core/views/public.py`; backend acceptance tests |
| FR-PUB-03 | ACTIVE team details include team information, manager information, the complete player roster, all five starting positions, and waiting-list information for players without assigned slots. Non-ACTIVE team details return HTTP 404. | `core/serializers/teams.py`; `frontend/src/pages/public/TeamDetail.jsx`; backend acceptance tests |
| FR-AUTH-01 | Registration requires first and last names, unique usernames and email addresses, and password confirmation. Passwords must contain at least eight characters and are checked against common passwords, entirely numeric passwords, and similarity to user attributes. | `core/serializers/users.py`; authentication tests; browser acceptance tests |
| FR-AUTH-02 | Login supports username, email, and legacy manager ID. Inactive accounts are rejected. Administrators use a separate login entry point. | `core/views/auth.py`; authentication tests; browser acceptance tests |
| FR-AUTH-03 | Role restrictions are enforced on the server. Supporters may edit their own profiles and favourites. Managers may manage their assigned ACTIVE teams. The custom administration console does not manage ADMIN accounts. | `core/permissions.py`; `core/views/auth.py`; `administration_panel/views/`; permission tests |
| FR-AUTH-04 | Logout revokes access and refresh tokens associated with the current login session, including rotated refresh tokens. Other independent login sessions remain valid. | `core/auth_utils.py`; `core/authentication.py`; authentication and concurrency tests |
| FR-SUP-01 | Profile information is retrieved for the authenticated user. Requests cannot select another user's profile through this endpoint. | `core/views/auth.py`; backend acceptance tests |
| FR-SUP-02 | Profile updates validate uniqueness, email format, field lengths, and six-digit hexadecimal colour values. Invalid requests do not modify existing records. | `core/serializers/users.py`; backend and browser acceptance tests |
| FR-SUP-03 | POST explicitly adds an ACTIVE team to favourites. Repeated addition is idempotent and preserves the same relationship. | `core/views/favourites.py`; favourites acceptance tests |
| FR-SUP-04 | DELETE removes the authenticated user's favourite. Favourites remain removable after teams become INACTIVE or ARCHIVED, while account and team records are preserved. | `core/views/favourites.py`; favourites acceptance tests |
| FR-SUP-05 | All favourited teams are displayed regardless of status, with their actual statuses shown. Non-ACTIVE teams retain a removal button but do not provide public team-detail links. | `frontend/src/components/TeamCard.jsx`; `frontend/e2e/srs.spec.js` |
| FR-MGR-01 | Only unassigned managers may claim an unoccupied ACTIVE team. Direct team switching is rejected when the manager already has an appointment. | `core/services.py`; `frontend/src/pages/manager/TeamAssignment.jsx`; acceptance and concurrency tests |
| FR-MGR-02 | When a team becomes non-ACTIVE, its manager's `team` and `appointed_at` fields are cleared in the same transaction, revoking management permissions. | `core/models.py`; backend and browser acceptance tests |
| FR-MGR-03 | The complete roster includes all players still referencing the team, including RELEASED players, and displays their actual statuses. Management operations are rejected without an ACTIVE appointment. | `core/views/managers.py`; `frontend/src/pages/manager/RosterManagement.jsx`; acceptance tests |
| FR-MGR-04 | Player signing validates the player's name, one of five valid positions, and an optional jersey number between 1 and 99. New players receive ACTIVE status on the server. | `core/serializers/players.py`; `core/views/managers.py`; boundary acceptance tests |
| FR-MGR-05 | Only ACTIVE, unassigned players belonging to the team may be placed in vacant starting slots numbered 1 to 5. Occupied slots and already assigned players are rejected without changing the lineup. The interface lists only vacant slots. | `core/services.py`; backend, concurrency, and browser acceptance tests |
| FR-MGR-06 | Removing a starting-slot assignment preserves the player and team relationship. Team players without slots belong to the waiting list, although only ACTIVE players may enter starting positions. | `core/services.py`; `core/views/managers.py`; manager acceptance tests |
| FR-ADM-01 | A separate `/control/login` route and custom administration console are implemented. Backend access requires an active ADMIN account with staff privileges. Supporters and managers are denied access. | `administration_panel/views/`; permission and browser acceptance tests |
| FR-ADM-02 | Administrators can view Supporter and Manager account details, including the required identity, contact, status, and colour information. | `administration_panel/views/`; `frontend/src/pages/admin/AdminUsers.jsx`; acceptance tests |
| FR-ADM-03 | Accounts support Edit, Save, and Cancel. Permitted name, phone, and colour fields are validated on the server before modification. | Account serializers; `frontend/src/pages/admin/AdminUsers.jsx`; acceptance tests |
| FR-ADM-04 | Activation and deactivation preserve the account record. Deactivation requires confirmation. Deactivated accounts cannot log in, and their existing sessions are revoked. | Account models; authentication tests; `frontend/src/pages/admin/AdminUsers.jsx`; browser acceptance tests |
| FR-ADM-05 | Team creation supports names, descriptions, colours, status, founding year, and an optional slug. Required fields, uniqueness, lengths, and years between 1800 and 2100 are validated. Generated slugs handle collisions. | `core/serializers/teams.py`; `frontend/src/pages/admin/AdminTeams.jsx`; boundary and browser acceptance tests |
| FR-ADM-06 | Team editing supports all three statuses and the specified fields. Invalid requests preserve existing records. Save and Cancel interactions are implemented. | Team serializers; `frontend/src/pages/admin/AdminTeams.jsx`; acceptance tests |
| FR-ADM-07 | Changing a team to a non-ACTIVE status clears its manager appointment and appointment timestamp while preserving the team, manager, and players. | `core/models.py`; backend acceptance tests |
| FR-ADM-08 | Manager assignment requires an active MANAGER account without an existing appointment. The target team must be ACTIVE and unoccupied. The interface lists eligible managers. | `core/services.py`; `frontend/src/pages/admin/AdminTeams.jsx`; acceptance and concurrency tests |
| FR-ADM-09 | A replacement request performs manager replacement within one transaction. If the new appointment fails, the previous appointment and timestamp are preserved. | `core/services.py`; failure-injection tests; browser acceptance tests |
| FR-ADM-10 | Manager withdrawal requires confirmation and clears both `team` and `appointed_at`, while preserving the account, team, and players. | `core/services.py`; `frontend/src/pages/admin/AdminTeams.jsx`; acceptance tests |

Relevant acceptance test files include:

- [SRS requirements](../backend/core/test/test_srs_requirements.py)
- [Concurrency](../backend/core/test/test_srs_concurrency.py)
- [Schema migrations](../backend/core/test/test_srs_migrations.py)
- [Administrator CRUD and permissions](../backend/administration_panel/test/test_crud_and_permissions.py)
- [Browser SRS flows](../frontend/e2e/srs.spec.js)

This mapping identifies the implementation and supporting evidence.
It is not a percentage-based measure of SRS compliance.

## 2. Database Design and Integrity

The migration
[0003_srs_reference_schema.py](../backend/core/migrations/0003_srs_reference_schema.py)
changes database storage and maps existing data.

### 2.1 Data Representation

- User roles and team statuses use `SmallIntegerField` values from 1 to 3,
  enforced by SQL CHECK constraints.
- `PositionType` contains five fixed reference records.
- `PlayerStatus` contains four fixed reference records.
- Player position and status use actual foreign keys with PROTECT
  deletion behaviour.
- Fixed reference ID/label pairs are enforced through SQL CHECK
  constraints, and reference records are protected against deletion
  through controlled ORM operations.
- The database column for `Player.joined_at` is renamed to `created_at`,
  preserving existing timestamps. The legacy API field `joined_at`
  remains supported.

JSON responses continue to use `USER/MANAGER/ADMIN`,
`ACTIVE/INACTIVE/ARCHIVED`, and position labels. The frontend does not
depend on the integer database codes.

### 2.2 Constraints and Relationships

The database enforces:

- One manager profile per user.
- At most one manager per team.
- At most one starting-slot assignment per player.
- At most one assignment per slot within a team.
- At most one favourite relationship per user/team pair.
- Starting-slot numbers from 1 to 5.
- Optional jersey numbers from 1 to 99.
- Optional founding years from 1800 to 2100.
- `ManagerProfile.team` and `appointed_at` either both NULL or both
  non-NULL.

The schema includes one-to-one, one-to-many, and many-to-many
relationships. Favourites provide the user/team many-to-many
relationship through the corresponding relationship model.

### 2.3 Transactional Lifecycle Rules

Appointment creation, replacement, withdrawal, team deactivation, and
team deletion maintain the appointment-pair invariant.

Changes to a player's team or status and removal of incompatible
starting-slot assignments occur within the same transaction.
Controlled `model.save` and `QuerySet.update` paths are covered.
If cleanup fails, the operation is rolled back.

Deletion behaviour includes:

- Deleting a team sets its players' team references to NULL, removes
  associated starting slots, and clears manager appointments.
- Deleting a user cascades to the manager profile and favourites.
- Deleting a player cascades to the starting-slot assignment.

Cross-table role eligibility, team eligibility, and slot compatibility
are enforced through controlled services and transactions. They are not
represented as single-table SQL CHECK constraints.

Public registration creates only Supporter accounts. Administrator
creation of a Manager account creates its manager profile within
the same transaction.

Direct raw SQL writes that bypass application services are outside these
controlled entry points. The application does not claim that every
cross-table business rule is enforced against arbitrary raw SQL writes.

### 2.4 Additional Features

Announcements, auditing, administrator player management, weather
integration, XML/SOAP, CSV export, and Docker support are extensions.
They do not replace any of the 28 core functional requirements.

## 3. Acceptance Verification and Migration

Commands and verification scope are documented in
[TESTING.md](TESTING.md).

Core tests are located in `backend/core/test/`.
Administrator tests are located in `backend/administration_panel/`.

### 3.1 Verification Results and Scope

Backend verification on 2026-10-14 used default Django test discovery
after repairing the test-directory layout. It preceded the subsequent
development-launcher changes.

| Verification Item | Recorded Result | Date and Scope |
| --- | --- | --- |
| Backend tests | 148/148 passed | 2026-10-14 |
| Combined line/branch coverage | 100%; 1519 statements and 330 branches | 2026-10-14; core and administration_panel, excluding tests and migration source |
| Coverage gate | 85% threshold passed | 2026-10-14 |
| Django system checks | Passed | 2026-10-14 |
| Migration drift check | No changes detected | 2026-10-14 |
| Google Chrome (154.0.8037.98) | 8/8 passed | Historical result, 2026-10-08 |
| Chromium | 8/8 passed | Historical result, 2026-10-08 |
| Firefox | 8/8 passed | Historical result, 2026-10-08 |
| Frontend ESLint and build | Passed | Historical result, 2026-10-08 |
| Production configuration check | Passed with explicit production settings | Historical result, 2026-10-08 |

The historical browser checks passed without retries. They have not
yet been rerun for the current revision.

Google Chrome used a separate browser-channel configuration from
Chromium and Firefox, consistent with the primary assessment browser
specified in Assignment 2.

These results support the executed scenarios. They do not prove
correctness for every possible input or system state.

The coverage percentage applies only to the stated application source
set. It does not include the entire repository, measure SRS compliance,
or guarantee a grade.

### 3.2 Historical Database Migration Verification

The following manual migration results were recorded on 2026-10-08
against the database used at that time. Record counts and backup details
do not describe a fresh clone or its newly seeded database.

The 2026-10-14 backend suite also passed the automated migration tests.
Those tests are separate from this historical manual verification.

The migration was tested against an independent copy of an existing
database through this sequence:

1. Upgrade to the new schema.
2. Roll back to the previous schema.
3. Reapply the new migration.
4. Verify preservation of accounts, teams, players, manager profiles,
   favourites, starting slots, and their corresponding IDs.

Additional tests checked that:

- Invalid legacy values cause migration failure without partial updates.
- Invalid derived relationships are cleaned up.
- Fixed reference records are restored after a database flush.

The application database used for the historical verification was
subsequently upgraded to migration `0003`.

The recorded preserved data was:

| Data Type | Preserved Records |
| --- | ---: |
| Accounts | 8 |
| Teams | 7 |
| Players | 54 |
| Manager profiles | 5 |
| Favourites | 2 |
| Starting-slot assignments | 35 |

Original fields and IDs were checked against expected encoded values
and timestamp mappings.

SQLite `integrity_check` completed successfully, and no foreign-key
violations were detected.

The historical pre-migration backup location and SHA-256 hash are
documented in [SRS_VERIFICATION.json](SRS_VERIFICATION.json).
That location refers to the original verification environment; it is
not a file supplied by a fresh clone.

The historical verification did not overwrite the existing database
using demo initialisation.

### 3.3 Limitations of Reverting to the Previous Schema

During the upgrade, invalid appointment timestamps associated with
unassigned managers were converted to NULL.

Reverting to the old schema cannot recover discarded timestamps.
The rollback satisfies the old non-null structure by inserting the
current timestamp.

Restoring the complete original state therefore requires the
pre-migration database backup.

### 3.4 Historical Audit Records

[SRS_COMPLIANCE_AUDIT.md](SRS_COMPLIANCE_AUDIT.md) and
[SRS_AUDIT_EVIDENCE.json](SRS_AUDIT_EVIDENCE.json) are historical
snapshots created before the relevant fixes.

They must not be interpreted as descriptions of unresolved defects
in the current implementation.

[SRS_VERIFICATION.json](SRS_VERIFICATION.json) records historical
database verification evidence. It should be read with its original
date and environment.

Evaluate the implementation using the current source, this mapping,
[TESTING.md](TESTING.md), and newly executed verification results
together.

## 4. Assessment Evidence Still Required

This implementation record does not replace:

- The Assignment 2 report completed using the required template.
- A demonstration video within the permitted duration.
- Demonstration of the working features used for functionality marks.
- Technical interview participation and understanding.
- Genuine development history, member contributions, and PR reviews.

Repository documentation should describe only implemented features
and checks that were actually executed. New verification results
should record their date, applicable revision, commands, and scope.
