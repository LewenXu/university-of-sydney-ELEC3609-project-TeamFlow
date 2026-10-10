# Assignment 1 Implementation and Acceptance Verification Record

**Verification Date:** 2026-10-08.

This verification is based on the 28 functional requirements (FRs), data model, integrity constraints, and wireframe interactions documented in the team's submitted `ELEC3609 Assignment 1 (2).pdf` (39-page design report). The Assignment 2 assessment criteria in `asm2.pdf` were also used as a reference.

The Assignment 1 document is the team's design report, not the official Assignment 1 marking rubric issued by the teaching staff. This record describes how the implementation aligns with the submitted design. It does not establish that the Assignment 1 report or the final submission will necessarily receive full marks. The demonstration video, technical interview, and evidence of genuine contributions from team members—including branches, pull requests (PRs), and reviews—must still satisfy the course requirements.

## 1. Mapping of the 28 Functional Requirements

In the table below, the `core` path refers to `backend/backend/core`, while the `admin` path refers to `backend/backend/administration_panel`.

Acceptance tests verify successful operations, permission and input validation failures, and the state of records after rejected operations.

| Requirement | Current Implementation and Acceptance Criteria | Primary Evidence |
| --- | --- | --- |
| FR-PUB-01 | The homepage displays all ACTIVE teams without limiting the results to the first four. | `core/views.py`; `test_srs_requirements.py` |
| FR-PUB-02 | Search queries are trimmed of leading and trailing whitespace and matched case-insensitively against `local_name`, `team_name`, and `description`. An empty query returns all ACTIVE teams. | `core/views.py`; backend acceptance tests |
| FR-PUB-03 | ACTIVE team details include team information, manager information, the complete player roster, all five starting positions, and waiting-list information for every player without an assigned slot. Non-ACTIVE team details return HTTP 404. | `core/serializers.py`; `TeamDetail.jsx`; backend acceptance tests |
| FR-AUTH-01 | Registration requires first and last names, unique usernames and email addresses, and password confirmation. Passwords must contain at least eight characters and are checked against common passwords, entirely numeric passwords, and passwords similar to user attributes. | `core/serializers.py`; authentication and browser tests |
| FR-AUTH-02 | Login supports username, email, and legacy manager ID. Inactive accounts are rejected, and administrators use a separate login entry point. | `core/views.py`; authentication and browser tests |
| FR-AUTH-03 | Role-based restrictions are enforced on the server: Supporters may edit their own profiles and favourites, managers may manage their assigned ACTIVE teams, and the custom administration console does not manage ADMIN accounts. | `core/permissions.py`, `core/views.py`; `admin/views.py`; permission tests |
| FR-AUTH-04 | Logout immediately revokes the access and refresh tokens associated with the current login session, including rotated refresh tokens. Other independent login sessions remain valid. | `core/auth_utils.py`, `core/authentication.py`; authentication and real concurrency tests |
| FR-SUP-01 | Profile information is retrieved for the currently authenticated user. Requests cannot select or access another user's profile through this endpoint. | `core/views.py`; backend acceptance tests |
| FR-SUP-02 | Profile updates validate uniqueness, email format, field lengths, and six-digit hexadecimal colour values before saving. Invalid requests do not modify existing records. | `core/serializers.py`; backend and browser tests |
| FR-SUP-03 | POST explicitly adds an ACTIVE team to favourites. Repeated addition is idempotent and preserves the same relationship. | `core/views.py`; favourites acceptance tests |
| FR-SUP-04 | DELETE removes the authenticated user's favourite. Favourites remain removable after teams become INACTIVE or ARCHIVED, while user and team records are preserved. | `core/views.py`; favourites acceptance tests |
| FR-SUP-05 | All favourited teams are displayed regardless of status, with their actual statuses shown. Non-ACTIVE teams retain a removal button but do not provide public team-detail links. | `TeamCard.jsx`; `frontend/e2e/srs.spec.js` |
| FR-MGR-01 | Only unassigned managers may claim an unoccupied ACTIVE team. Direct team switching is rejected when the manager already has an appointment. | `core/services.py`; `TeamAssignment.jsx`; acceptance and concurrency tests |
| FR-MGR-02 | When a team becomes non-ACTIVE, the manager's `team` and `appointed_at` fields are cleared within the same transaction, revoking management permissions. | `core/models.py`; backend and browser tests |
| FR-MGR-03 | The complete roster includes every player still referencing the team, including RELEASED players, and displays their actual statuses. Management operations are rejected without an ACTIVE appointment. | `core/views.py`; `RosterManagement.jsx`; acceptance tests |
| FR-MGR-04 | Player signing validates the player's name, one of five valid positions, and an optional jersey number between 1 and 99. Newly signed players are assigned ACTIVE status on the server. | `core/serializers.py`, `core/views.py`; boundary acceptance tests |
| FR-MGR-05 | Only ACTIVE, unassigned players belonging to the team may be placed in vacant starting slots numbered 1–5. Requests involving occupied slots or already assigned players are rejected without changing the existing lineup. The interface lists only vacant slots. | `core/services.py`; backend, concurrency, and browser tests |
| FR-MGR-06 | Removing a starting-slot assignment preserves the player and team relationship. Every team player without a slot belongs to the waiting list, although only ACTIVE players may be assigned to starting positions. | `core/services.py`, `core/views.py`; manager acceptance tests |
| FR-ADM-01 | A separate `/control/login` route and custom administration console are implemented. Backend access requires an active ADMIN account with staff privileges. Supporters and managers are denied access. | `admin/views.py`; permission and browser tests |
| FR-ADM-02 | Administrators can view details of Supporter and Manager accounts, including the required identity, contact, status, and colour information. | `admin/views.py`; `AdminUsers.jsx`; browser tests |
| FR-ADM-03 | The complete Edit/Save/Cancel workflow is implemented for accounts. Permitted name, phone, and colour fields can be modified, with server-side validation of lengths and formats. | Account serializers; `AdminUsers.jsx`; acceptance tests |
| FR-ADM-04 | Account activation/deactivation preserves the account record and requires confirmation before deactivation. Deactivated accounts cannot log in, and existing sessions are revoked. | Account models and authentication tests; `AdminUsers.jsx`; browser tests |
| FR-ADM-05 | Team creation supports names, descriptions, colours, status, founding year, and an optional slug. Required fields, uniqueness, lengths, and founding years between 1800 and 2100 are validated. Automatically generated slugs handle collisions. | `core/serializers.py`; `AdminTeams.jsx`; boundary and browser tests |
| FR-ADM-06 | Complete team editing supports all three statuses and the specified fields. Invalid requests preserve existing records, and the Save/Cancel workflow is fully implemented. | Team serializers; `AdminTeams.jsx`; acceptance tests |
| FR-ADM-07 | Changing a team to a non-ACTIVE status automatically clears its manager appointment and appointment timestamp while preserving the team, manager, and players. | `core/models.py`; backend acceptance tests |
| FR-ADM-08 | Manager assignment verifies that the manager has an active account, the MANAGER role, and no existing appointment, while the target team must be ACTIVE and unoccupied. The interface displays only eligible managers. | `core/services.py`; `AdminTeams.jsx`; acceptance and concurrency tests |
| FR-ADM-09 | A single replacement request performs manager replacement within one transaction. If the new appointment fails, the previous appointment and timestamp are preserved. | `core/services.py`; failure-injection tests; browser verification of a single request |
| FR-ADM-10 | Manager withdrawal requires confirmation and clears both `team` and `appointed_at`, while preserving the account, team, and players. | `core/services.py`; `AdminTeams.jsx`; acceptance tests |

The main additional backend acceptance test files are [test_srs_requirements.py](../backend/backend/core/test/test_srs_requirements.py), [test_srs_concurrency.py](../backend/backend/core/test/test_srs_concurrency.py), and [test_srs_migrations.py](../backend/backend/core/test/test_srs_migrations.py).

The browser acceptance test file is [srs.spec.js](../frontend/e2e/srs.spec.js).

## 2. Database Design and Integrity

The migration [0003_srs_reference_schema.py](../backend/backend/core/migrations/0003_srs_reference_schema.py) modifies the database storage structure and maps existing data:

- `User.role` and `Team.status` use `SmallIntegerField` values from 1 to 3, enforced by SQL CHECK constraints.
- Two reference models are introduced: `PositionType` (five fixed records) and `PlayerStatus` (four fixed records). `Player.position` and `Player.status` are actual foreign keys with PROTECT deletion behaviour. Fixed ID/label pairs are enforced through SQL CHECK constraints, and fixed reference records are protected against deletion through the ORM.
- The database column for `Player.joined_at` is renamed to `created_at`, preserving existing timestamps. Compatibility with the legacy API field `joined_at` is retained.
- `ManagerProfile.team` and `appointed_at` must either both be NULL or both be non-NULL, enforced by an SQL CHECK constraint. Appointment creation, replacement, withdrawal, team deactivation, and deletion maintain this rule.
- Team founding years must be NULL or between 1800 and 2100; jersey numbers must be NULL or between 1 and 99; and starting-slot numbers must be between 1 and 5. These rules are enforced by both API validation and SQL CHECK constraints.
- Uniqueness constraints ensure at most one manager profile per user, one manager per team, one starting slot per player, one assignment per slot within each team, and one favourite relationship per user/team pair.
- Changes to a player's team or status and the removal of incompatible starting-slot assignments occur within the same transaction. This covers controlled application paths using `model.save` and `QuerySet.update`. If cleanup fails, the entire operation is rolled back.
- Deleting a team sets its players' team references to NULL, removes associated starting slots, and clears manager appointments. Deleting a user cascades to their manager profile and favourites, while deleting a player cascades to their starting-slot assignment.
- Cross-table role eligibility, team eligibility, and slot compatibility are enforced through controlled services and transactions, rather than incorrectly representing them as single-table SQL CHECK constraints. Registration creates only Supporter accounts. When an administrator creates a Manager account, the manager profile is created within the same transaction. Direct raw SQL writes that bypass the application are outside these controlled entry points.

JSON responses continue to use `USER/MANAGER/ADMIN`, `ACTIVE/INACTIVE/ARCHIVED`, and position labels. The frontend therefore does not depend on the integer codes used internally by the database.

Additional features—including announcements, auditing, weather integration, and XML/SOAP—are retained, but they do not replace any core functional requirements.

## 3. Acceptance Verification and Migration

Current verification commands and results are documented in [TESTING.md](TESTING.md). Core tests are located in `backend/backend/core/test/`, as required by the project structure. The complete test suite also includes administrator tests.

### 3.1 Final Verification Results

The recorded final verification results are:

| Verification Item | Recorded Result |
| --- | --- |
| Backend tests | 110/110 passed |
| Combined application line and branch coverage | 95% |
| Google Chrome (154.0.8037.98) | 8/8 passed |
| Chromium | 8/8 passed |
| Firefox | 8/8 passed |
| Frontend ESLint and build | Passed |
| Django system checks | Passed |
| Migration consistency checks | Passed |
| `check --deploy` with explicit production configuration | Passed |

All browser tests passed without retries.

These results provide evidence for the executed scenarios but do not constitute formal proof of correctness for every possible input or system state.

Google Chrome was tested using a separate browser-channel configuration, consistent with the primary assessment browser specified on page 6 of Assignment 2. Its results are recorded separately from the Chromium and Firefox results.

### 3.2 Database Migration Verification

The migration was first tested against an independent copy of an existing database through the following sequence:

1. Upgrade to the new schema.
2. Roll back to the previous schema.
3. Reapply the new migration.
4. Verify the preservation of accounts, teams, players, manager profiles, favourites, starting slots, and their corresponding IDs.

Additional tests verified that invalid legacy values cause the migration to fail atomically, that only invalid derived relationships are cleaned up, and that reference records are restored after a database flush.

The actual application database was subsequently upgraded successfully to migration `0003`.

The following records were preserved:

| Data Type | Preserved Records |
| --- | ---: |
| Accounts | 8 |
| Teams | 7 |
| Players | 54 |
| Manager profiles | 5 |
| Favourites | 2 |
| Starting-slot assignments | 35 |

All original fields and IDs were verified against their expected encoded values and timestamp mappings.

SQLite's `integrity_check` completed successfully, and no foreign-key violations were detected.

The location and SHA-256 hash of the pre-migration database backup are documented in [SRS_VERIFICATION.json](SRS_VERIFICATION.json).

The existing database was not overwritten using demo initialisation.

### 3.3 Limitations of Reverting to the Previous Schema

During the upgrade, invalid appointment timestamps associated with unassigned managers were correctly converted to NULL.

When reverting to the old schema, these discarded timestamps cannot be recovered. The rollback can only satisfy the old non-null structure by inserting the current timestamp.

Therefore, restoring the complete original state requires the pre-migration database backup.

### 3.4 Historical Audit Records

[SRS_COMPLIANCE_AUDIT.md](SRS_COMPLIANCE_AUDIT.md) and `SRS_AUDIT_EVIDENCE.json` are historical snapshots created before the fixes were implemented. They must not be interpreted as descriptions of the current implementation.

The current implementation should instead be evaluated using this document, [TESTING.md](TESTING.md), and newly executed verification results together.