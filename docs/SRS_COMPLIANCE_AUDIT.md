# TeamFlow Compliance Audit Against Assignment 1

> This document and `SRS_AUDIT_EVIDENCE.json` are historical snapshots
> taken before the relevant fixes were implemented. For subsequent fixes,
> current requirement mappings, and acceptance results, refer to
> [SRS_IMPLEMENTATION.md](SRS_IMPLEMENTATION.md).
> Do not interpret the historical defect statuses below as conclusions
> about the current version.

**Audit Date:** 2026-10-08.

**Scope:** The local Django/React project at the time of the audit.

**References:** The 28 functional requirements (FRs), ERD, integrity
constraints, and wireframe interactions in
`ELEC3609 Assignment 1 (2).pdf`
(39 pages, System & Database Design Report), with additional reference
to the Assignment 2 marking criteria in `asm2.pdf`.

**Historical conclusion:** The application at the time of this audit
could not be considered fully compliant with all SRS requirements,
nor could it be assumed to achieve full marks under the written rubric.
Reproducible conflicts with business rules, deviations from the database
design, and missing administrative operations were identified.

This document records a historical audit snapshot. During that audit,
no business logic, migration files, or existing test assertions were
modified, and no commits or pushes were made.

The Assignment 1 PDF is the team's submitted design report, not the
official Assignment 1 marking rubric issued by the teaching staff.
Therefore, this audit can verify whether the implementation conformed
to the submitted design, but it cannot establish that the Assignment 1
report itself deserves full marks.

Assignment 2 functionality marks depend on the demonstration video,
while project management marks depend on genuine collaboration history.
Neither can be guaranteed solely through inspection of the local codebase.

References to the "current" or "existing" implementation within the
historical findings below mean the implementation inspected on
2026-10-08, not the latest repository revision.

## 1. Audit Scope and Evidence

- Reviewed the PDF's functional requirements, data model, integrity rules,
  wireframe interactions, and traceability matrix. Also inspected rendered
  images of the ERD and key wireframes.
- Compared the requirements against the models, migrations, serializers,
  permissions, services, APIs, React pages, and existing tests.
- Executed 30 targeted probes using a temporary Django test database.
  All changes were rolled back, and the test database was destroyed
  afterward. The application database was not modified.
- The targeted probes were intentionally selected around suspected
  defects. Of the 30 observations, 27 did not conform to strict SRS
  expectations, while the remaining 3 control observations did conform.
  **These are not 30 independent functional requirements, nor do they
  represent a grade or system pass rate.** A single defect may affect
  multiple requirements, and a single requirement may involve multiple
  observations.
- Re-ran the existing complete backend test suite: 62/62 tests passed,
  with no Django system check issues. However, the existing tests were
  not all written according to the acceptance conditions in this PDF,
  and some assertions directly contradicted those conditions.
- Chrome/Firefox interactions, frontend lint/build, and coverage
  calculations were not re-executed during this audit. Frontend gaps were
  identified by comparing component source code with the design documents.
  The previously reported 97% coverage must not be interpreted as the
  SRS compliance rate for this audit.

Machine-readable observation records are available in
[SRS_AUDIT_EVIDENCE.json](SRS_AUDIT_EVIDENCE.json).

The temporary reproduction script was saved at
`C:/Users/13267/AppData/Local/Temp/teamflow-srs-review-20261008/probe.py`.
This is a historical environment path, not a file supplied in the
repository. The script was not included in Django's normal test
discovery process.

## 2. Requirement-by-Requirement Assessment of the 28 Functional Requirements

All assessments in this section describe the implementation inspected
on 2026-10-08.

**"Compliant"** means that the functional path inspected during this audit
matched the corresponding FR. It does not guarantee correctness for every
possible input, concurrency scenario, or final assessment result.

**"Partial"** means that the main functionality existed but had
identifiable gaps.

**"Conflict"** means that the implementation followed behaviour that
directly contradicted the specified requirement.

**"Missing"** means that essential functionality had not been implemented.

Wireframe-specific details are discussed separately in Section 4.

| FR | PDF Pages | Requirement and Observed Implementation | Historical Assessment |
| --- | --- | --- | --- |
| FR-PUB-01 | 6, 17, 21 | The homepage must display all ACTIVE teams. `HomeSummaryView` limits the result to the first four teams; a probe with seven teams returned only four. The Explore page displaying all teams does not replace the homepage requirement. | Partial |
| FR-PUB-02 | 6, 22 | `TeamListView` removes leading and trailing whitespace and performs case-insensitive matching (`icontains`) against `local_name`, `team_name`, and `description`. An empty query returns all ACTIVE teams. Targeted searches involving case differences and whitespace behaved as expected. | Compliant |
| FR-PUB-03 | 6, 23 | ACTIVE team details include team information, manager information, the complete player list, and occupied slots. The frontend displays all five positions and derives waiting-list indicators and counts from players without assigned slots. Non-ACTIVE team details return 404, as confirmed by the archived-team probe. | Compliant |
| FR-AUTH-01 | 6, 24 | Unique usernames/emails and password confirmation are implemented. However, the backend does not require `first_name` or `last_name`, and password similarity validation does not receive the prospective user object. The minimum password length is 10 in the configuration and HTML but 8 in the documentation. Registration succeeds without names and with a password identical to the username. | Partial |
| FR-AUTH-02 | 7, 25 | Standard login supports username/email and manager ID. Inactive accounts are rejected, and administrators use a separate login entry point. | Compliant |
| FR-AUTH-03 | 7 | Manager/Admin-specific endpoints enforce role checks, and personal profile information is obtained from `request.user`. However, the favourites endpoint only uses `IsAuthenticated`, allowing managers to modify favourites, contrary to the Supporter-only write permissions specified on page 18. | Partial |
| FR-AUTH-04 | 7, 27 | Browser cookies are cleared and refresh tokens are blacklisted during logout. However, an existing access JWT can still access protected APIs after logout. The replay probe returned 200, indicating that immediate backend session invalidation is missing. | Partial |
| FR-SUP-01 | 7, 27 | `/auth/me/` retrieves the currently authenticated user. The Profile page displays the required personal information, and the endpoint does not allow the requester to select another user. | Compliant |
| FR-SUP-02 | 7-8, 27 | Profile updates validate uniqueness, length, email format, and colour values before saving. The invalid-colour probe returned 400. | Compliant |
| FR-SUP-03 | 8, 23 | The existing toggle operation reverses the relationship on every request. Sending the same add request twice deletes the existing favourite, so explicit and idempotent addition behaviour is missing. | Partial |
| FR-SUP-04 | 8, 26 | ACTIVE favourites can be removed while preserving user and team records. However, lookups for non-ACTIVE teams fail, and removing an archived favourite returns 404, leaving the relationship unchanged. | Partial |
| FR-SUP-05 | 8, 26 | The dashboard API returns only ACTIVE favourites, hiding INACTIVE and ARCHIVED favourites. `TeamCard` always displays an Active label and a detail link, so it does not satisfy the required card behaviour for non-ACTIVE teams. | Partial |
| FR-MGR-01 | 8, 29 | The system checks that the target team is ACTIVE and has no assigned manager, but it does not reject a manager who already has an appointment. The API returns 200 and directly switches teams, while the page provides a Switch operation. | Conflict |
| FR-MGR-02 | 9, 28 | Changing a team's status from ACTIVE to INACTIVE/ARCHIVED does not automatically clear the manager's appointment. The `team_id` remains assigned after deactivation. | Missing |
| FR-MGR-03 | 9, 30 | The roster API excludes RELEASED players, contrary to the requirement to include all players still referencing the team. It checks only whether the team reference is non-null, allowing rosters for non-ACTIVE teams. The page also does not render a complete roster table using `all_players`. | Partial |
| FR-MGR-04 | 9, 30-31 | Name, position, jersey number, and team eligibility validation exist. However, `PlayerSerializer` allows the status to be supplied during creation, enabling managers to create INJURED players instead of requiring all newly signed players to be ACTIVE. | Partial |
| FR-MGR-05 | 9, 30-31 | The implementation checks player status, team ownership, and slot range 1-5. However, it deletes the player's existing slot and the target slot before creating the new assignment. Conflicting requests therefore silently move or replace assignments, whereas the SRS requires rejection without modifying existing data. | Conflict |
| FR-MGR-06 | 9, 30-31 | Removing a slot preserves the player and team relationship. However, the waiting list excludes RELEASED players who still belong to the team, and the removal service does not verify that the team is ACTIVE. | Partial |
| FR-ADM-01 | 10, 32-33 | A custom administrator interface and separate login are implemented. Backend access requires an active account with ADMIN role and `is_staff`. Supporters and managers are rejected. | Compliant |
| FR-ADM-02 | 10, 34 | The user list API contains profile fields, but there is no usable detail view for a selected account. Detail GET returns 405, the page has no View operation, and not all required profile information is displayed. GET itself is not mandated by the SRS; the actual gap is the absence of a usable account detail interface. | Partial |
| FR-ADM-03 | 10, 34-35 | The PATCH serializer supports name, phone, and colour updates with validation. However, the page only supports creation and activation/deactivation, without the required Edit/Save/Cancel workflow for a selected account. | Partial |
| FR-ADM-04 | 10, 34-35 | Activation/deactivation APIs and buttons exist. Account records are preserved, and login checks account activity. However, the deactivation confirmation step shown in the wireframe is missing. | Compliant (FR); incomplete wireframe |
| FR-ADM-05 | 11, 36-37 | Team creation and uniqueness validation for slugs, names, and colours exist. However, the backend accepts `founded_year=1799` and `2101`; `status` and `accent_color` may be omitted. The creation form does not allow users to select a status or enter an optional custom slug. | Partial |
| FR-ADM-06 | 11, 36-37 | PATCH supports relevant fields but lacks year-range validation. The page has no complete Edit form and only allows ACTIVE/INACTIVE toggling. It cannot edit all required information or set a team to ARCHIVED. | Partial |
| FR-ADM-07 | 11, 36-37 | This shares the defect identified in FR-MGR-02: changing team status does not clear the manager appointment within the same transaction. | Missing |
| FR-ADM-08 | 11, 36-37 | A manager assignment interface exists and validates the target team. However, the service does not fully enforce manager account activity, role eligibility, or the absence of an existing appointment. A probe assigning an inactive manager returned 200. | Partial |
| FR-ADM-09 | 11-12, 36-37 | No atomic replacement operation or corresponding page entry exists. The `replace` action returns "Unsupported action", while assigning to an occupied team is rejected. Performing withdraw and assign as separate requests cannot guarantee preservation of the original appointment if replacement fails. | Missing |
| FR-ADM-10 | 12, 36-37 | The withdraw API preserves the account and team, but the administration page lacks a Remove Assignment confirmation workflow. Furthermore, `appointed_at` is not cleared after withdrawal, violating the database rules. | Partial |

These assessment categories must not be converted into numerical scores.
The rubric does not assign equal weight to every FR, and several
requirements share underlying defects.

## 3. Data Model and Database Constraints

This section records the schema and integrity differences observed
during the historical audit.

### 3.1 Eight Required Business Tables

| Table Specified in PDF | Model at Audit Time | Historical Assessment |
| --- | --- | --- |
| CUSTOM_USER | CustomUser | Exists; `role` is stored as a string rather than SMALLINT {1,2,3}. |
| MANAGER_PROFILE | ManagerProfile | Exists; `appointed_at`, lifecycle behaviour, and eligibility rules do not comply. |
| TEAM | Team | Exists; `status` is stored as a string, and the year-range constraint is missing. |
| PLAYER | Player | Exists; `position` and `status` are stored as strings without the required foreign keys. `joined_at` differs from the ERD's `created_at` field name. |
| ACTIVE_SLOT | ActiveSlot | Exists; uniqueness constraints are present, but the SQL CHECK for range 1-5 is missing, and conflict-handling behaviour contradicts the SRS. |
| FAVOURITE | Favourite + explicit M2M through | Exists; the composite uniqueness constraint is present, but write permissions and listing/removal behaviour do not comply. |
| POSITION_TYPE | None | Missing; there are no fixed reference records for positions 1-5, unique labels, or PROTECT foreign keys. |
| PLAYER_STATUS | None | Missing; there are no fixed reference records for statuses 1-4, unique labels, or PROTECT foreign keys. |

`Announcement`, `AuditLog`, and `ExternalApiSnapshot` are extensions
and cannot replace the two reference tables explicitly required by
the SRS.

Using string choices is not inherently incorrect database design,
nor does it automatically imply a violation of Third Normal Form (3NF).
The issue here is that the implementation inspected during the audit
explicitly differed from the structure and referential integrity
constraints defined in the submitted design.

### 3.2 Strict Integrity Differences

1. **Manager appointment timestamps.** Page 17 requires `team_id` and
   `appointed_at` to be either both NULL or both non-NULL, enforced by a
   database CHECK constraint. At audit time, `appointed_at=auto_now_add`
   represents the profile creation time. It has a value even when the
   manager is unassigned, is not reset upon appointment, and is not
   cleared during withdrawal, deactivation, or team deletion.
   No corresponding CHECK constraint exists.

2. **Reference tables and integer domains.** Pages 12 and 17-19 require
   integer encodings with restricted values for `User.role` and
   `Team.status`, together with two reference foreign keys for Player.
   The implementation needs reference models, migrations containing
   fixed reference data, PROTECT relationships, and code-range
   constraints. Existing string values must be mapped safely.
   Merely adding two unused empty tables would not satisfy the
   requirements.

3. **Team founding year.** Page 17 requires a database constraint
   allowing NULL or values between 1800 and 2100. The serializer
   inspected during the audit does not reject positive integers outside
   this range; both 1799 and 2101 were accepted during creation.

4. **Database CHECK constraints for jersey numbers and slots.**
   Application validators do not replace SQL CHECK constraints.
   In the temporary database, `QuerySet.update` successfully wrote
   `jersey_number=100` and `slot_number=6`. Database-level range
   constraints must be added while retaining API validation.

5. **Atomic cleanup when a player's status or team changes.**
   Page 18 requires player updates and removal of incompatible slots
   to occur within the same transaction. At audit time,
   `AdminPlayerWriteSerializer` saves the player before deleting
   incompatible slots, without wrapping both operations in `atomic`.
   When a simulated cleanup failure occurred, the player became
   INJURED while the slot assignment remained.

6. **Consistency between manager profiles and roles.** The existing
   OneToOne relationship guarantees at most one profile per user, but
   does not independently guarantee that every MANAGER has exactly one
   profile and users with other roles have none. The administrator path
   for creating a MANAGER already uses an atomic operation, but the
   model and assignment service inspected during the audit still do
   not verify that the referenced user is eligible for the MANAGER role.
   Creation and role-change pathways should be unified, and existing
   data should be validated. Cross-table conditions must not be
   incorrectly represented as ordinary field-level checks.

7. **Existing correct deletion relationships.** Team to Player uses
   SET_NULL; Team to ActiveSlot uses CASCADE; User to
   ManagerProfile/Favourite uses CASCADE; and Player to ActiveSlot
   uses CASCADE. These match the corresponding design directions.
   However, after team deletion, the manager's team reference becomes
   NULL while `appointed_at` remains populated, requiring an
   additional fix.

8. **Derived data.** Most counts are calculated from the ORM rather
   than maintained as separate totals, which is an appropriate approach.
   However, manager roster/waiting-list and favourite filtering
   conditions inspected during the audit deviate from the SRS,
   so the derivation logic requires correction.

**Core evidence files:**

The links below use the current repository layout for navigation.
They point to current files and do not preserve the historical file
contents used for this audit. The findings remain a dated historical
record; see [SRS_IMPLEMENTATION.md](SRS_IMPLEMENTATION.md) for the
updated implementation mapping.

- [models.py](../backend/core/models.py):
  Fields, relationships, and constraints.
- [0001_initial.py](../backend/core/migrations/0001_initial.py):
  Initial migration design.
- [serializers.py](../backend/core/serializers.py):
  Registration, team, player, and account validation and updates.
- [services.py](../backend/core/services.py):
  Appointment and starting-slot transaction behaviour.
- [views.py](../backend/core/views.py):
  Homepage, favourites, complete manager rosters, and permissions.
- [admin views.py](../backend/administration_panel/views.py):
  Administrator resource operations.

## 4. Wireframe and Page Compliance

The SRS wireframes are low-fidelity designs. The implementation does
not need to reproduce their exact colours, decorations, or pixel
positions. What matters is that the required information, available
operations, and validation/confirmation workflows are implemented.

The differences below describe the pages inspected on 2026-10-08.

| Designed Page | Differences at Audit Time | Recommended Corrections at Audit Time |
| --- | --- | --- |
| Homepage (21) | Only the first four `featured_teams` are rendered. | Return and display all ACTIVE teams. |
| Favourites dashboard (26) | Non-ACTIVE favourites are hidden. Cards always display an Active label and a detail link. | Return all favourites and display their actual statuses. Only ACTIVE teams should link to public details; all favourites must remain removable. |
| Manager appointment (28-29) | The Switch operation remains available when the manager already has an appointment. | Allow self-service team claims only when unassigned. Distinguish claiming from withdrawal, and reject existing appointments on the server. |
| Complete manager roster (30-31) | Only starting-position cards and the waiting-list table are displayed; `all_players` is not used to render a complete roster. | Add a complete roster table showing actual player statuses. All players without slots must appear on the waiting list, while only ACTIVE players may be assigned. |
| Manager slot selection (30-31) | The dropdown includes all positions, including occupied ones. | Allow selection of vacant slots only, validate again on the backend, and reject conflicts without modifying the existing lineup. |
| Administrator accounts (34-35) | View/Edit operations are missing, and activation/deactivation occurs immediately. | Add account details, permitted field editing, Save/Cancel, validation/error feedback, and deactivation confirmation. |
| Administrator teams (36-37) | The creation form lacks status and optional slug inputs. Complete editing, Replace, and Remove Assignment are missing. | Add creation/editing fields and all three statuses, along with manager assignment, atomic replacement, and withdrawal confirmation. Filter eligible managers by active account, MANAGER role, and unassigned status. |

Related page files:

- `frontend/src/pages/admin/AdminUsers.jsx`
- `frontend/src/pages/admin/AdminTeams.jsx`
- `frontend/src/pages/manager/RosterManagement.jsx`
- `frontend/src/pages/manager/TeamAssignment.jsx`
- `frontend/src/components/TeamCard.jsx`

## 5. Historical Implications for the Assignment 2 Rubric

The following table records the implications identified during the
2026-10-08 audit. It is not a grading prediction for the current version.

| Rubric Criterion | Evidence Supported at Audit Time | Historical Gaps Preventing a Full-Marks Conclusion |
| --- | --- | --- |
| Database (4%) | ORM usage, real models, O2O/O2M/M2M relationships, and external API caching are present. | Reference tables, field types, CHECK constraints, and transaction rules differ from the submitted ERD. Having enough tables alone does not justify assuming full marks. |
| User Authentication (4%) | Login, registration, JWT, lockout/rate limiting, and refresh-token rotation exist. | Registration similarity/required-field validation is incomplete, and old access tokens can be replayed after logout. Page 4 of the rubric explicitly requires logout to invalidate sessions. |
| Admin Panel (2%) | A custom administration interface with access control exists. | Required account detail/edit, manager replacement, and withdrawal workflows are missing. Backend enforcement of eligible manager selection is incomplete. |
| AJAX / CSS and JavaScript (3% each) | Modular React components, Axios, and feedback components exist. | Missing page functionality cannot be compensated for by styling. After fixes, each workflow must still be tested in Chrome/Firefox. Source inspection alone cannot justify full marks. |
| Working Functionalities (5%) | Multiple genuine, access-controlled business functions are implemented. | Page 7 requires complete implementation of SRS core functionality, and page 9 emphasises completeness, reliability, and integration. The identified core business-rule conflicts remain unresolved at audit time. This criterion is also assessed through the demonstration video. |
| Backend Testing (3%) | All 62 existing tests passed during this audit. | Some tests validate behaviour that contradicts the SRS. Pages 10-11 of the rubric emphasise meaningful normal/failure scenarios and continuous testing throughout development. Coverage figures cannot replace correct assertions. |
| Project Management (2%) | The local project contains an organised structure and relevant documentation. | Genuine contributions from team members, branches, PRs, and review history must be demonstrated in the course repository. The remote repository was not rechecked during this audit, so its state cannot be inferred from an earlier snapshot. |
| Other Architecture/API/Modern Web Criteria | Existing structures and extensions may provide supporting evidence. | This audit focuses on SRS alignment. Previous inspections are not treated as newly verified evidence, and full marks for these criteria cannot be guaranteed. |

Page 4 of the Assignment 1 design report identifies announcements,
auditing, administrator player management, weather, XML/SOAP, CSV,
analytics, deployment, and CI/CD as extensions.

These design extensions may support certain technical criteria in
Assignment 2, but they do not replace missing core SRS functionality.
Their inclusion in the design report does not establish that every
extension, including CI/CD, has been implemented in the repository.

## 6. Historical Recommended Correction Order and Acceptance Criteria

The following correction plan was recorded during the audit.
For subsequent implementation and acceptance evidence, refer to
[SRS_IMPLEMENTATION.md](SRS_IMPLEMENTATION.md) and
[TESTING.md](TESTING.md).

### Phase 1: Database and Core Business Rules

1. Implement the reference tables, integer encodings, and necessary
   CHECK constraints through new migrations. Preserve existing data
   and safely map legacy fields. Standardise the API and frontend
   conventions for labels and encoded values.

2. Centralise manager appointment handling. Reject self-service claims
   from already appointed managers; validate all eligibility conditions
   during administrator assignments; introduce atomic replacement;
   and ensure withdrawal, status deactivation, and deletion consistently
   maintain `team_id` and `appointed_at`.

3. Reject starting-position assignments when the target slot is occupied
   or the player already has a slot, without deleting any existing
   relationships first. Player transfers and updates to non-ACTIVE
   statuses must atomically remove incompatible slot assignments.

4. Reject all manager roster and modification operations unless the
   manager has an ACTIVE appointment. Derive the complete roster and
   waiting list from team foreign keys and slot assignments, without
   incorrectly excluding RELEASED players.

### Phase 2: Favourites, Registration, Sessions, and Administrator Pages

5. Implement explicit favourite add/remove APIs. Addition must be
   idempotent and restricted to ACTIVE teams. Removal must be permitted
   for teams in any status. Both operations must be limited to active
   Supporters, and the favourites list must return all existing
   relationships.

6. Require names during registration on the backend. Perform password
   similarity validation using a prospective user containing the
   submitted `username`, `first_name`, `last_name`, and `email`.
   Resolve the inconsistent minimum password policies of 8 and 10
   characters according to the final approved SRS.

7. Implement a mechanism for revoking the current JWT session on the
   backend, such as session ID (`sid`) records or revocation status.
   Both access tokens and refresh tokens associated with that session
   must become invalid immediately. Clearing browser cookies alone
   is insufficient.

8. Complete account detail/edit functionality, full team editing, status
   selection during creation, archiving, and manager
   replacement/withdrawal confirmation. Correct favourite cards and
   the complete manager roster display.

9. Remove the fixed four-team limit from the homepage.

### Phase 3: Testing and Submission Evidence

10. Write tests based on the functional requirements. First correct
    existing assertions that permit direct team switching, overwriting
    occupied slots, or hiding RELEASED players who remain associated
    with a team. Tests and business logic must be updated together;
    do not merely change failing assertions to make them pass.

11. Add scenarios covering unchanged data after rejected operations,
    atomic replacement rollback, appointment removal after deactivation,
    archived favourites, registration password similarity, replaying old
    tokens after logout, and bypassing serializer validation through SQL
    CHECK tests. Perform actual concurrency verification for SQLite
    writes rather than assuming that the presence of `select_for_update`
    proves concurrency correctness.

12. Verify migrations both from an empty database and when upgrading
    existing data. Run the complete backend test suite and coverage
    analysis, followed by Chrome/Firefox interaction testing and
    frontend lint/build. Preserve reproducible evidence for all 28
    functional requirements.

13. Update README, API documentation, architecture documentation, and
    migration notes. At the time of this audit, README and
    `FEATURE_MIGRATION` described direct team switching and automatic
    replacement of occupied positions, both of which contradicted
    the SRS. These descriptions must be updated after the corresponding
    fixes.

14. Structure the demonstration video around the functional requirements,
    showing both core successful workflows and important rejection
    scenarios. Preserve genuine team collaboration history, PRs, and
    reviews in the course repository. Ensure that the submitted report
    accurately reflects the final implementation.

**Completion Criteria:** Every functional requirement should have an
identifiable implementation entry point, backend acceptance assertions,
and a demonstrable user interface. The ERD and integrity constraints
must align with the actual migrations, and both successful and rejected
operations must conform to the submitted design.

Even after meeting these criteria, the appropriate conclusion is that
**"the implementation has been verified against the specified
requirements"**, rather than that full marks are guaranteed.

Final grades remain subject to the teaching staff's assessment of the
complete submission materials.