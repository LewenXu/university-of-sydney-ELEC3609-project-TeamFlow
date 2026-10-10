# TeamFlow Feature Migration and SRS Rules

The current version uses the team's submitted Assignment 1 SRS as the source of business rules. The seed teams, manager IDs, and player data from the original Java system have been preserved. Where conflicts exist, the explicitly defined behaviour in the SRS takes precedence.

| Original Feature / SRS Workflow | Current Django/React Implementation | Acceptance Criteria |
| --- | --- | --- |
| Manager ID login | `resolve_login_user` + `ManagerProfile.legacy_manager_id` | The ID is only a login identifier; a password is also required. Inactive accounts must not be allowed to log in. |
| Self-service team assignment | `LeagueService.assign_manager_to_team` | The manager must not have an existing appointment, and the target team must be ACTIVE and have no assigned manager. Existing appointments must be rejected. |
| Team withdrawal | `LeagueService.withdraw_manager` | Clear the team assignment and `appointed_at`, while retaining the account, team, and players. |
| Administrator manager replacement | `LeagueService.replace_team_manager` | Remove the previous appointment and establish the new appointment within a single transaction. If the operation fails, the original appointment must remain unchanged. |
| Team deactivation/archiving | `Team.save` / status update service | Clear the manager appointment and appointment timestamp within the same transaction. |
| Player signing | `LeagueService.sign_player` | The team must currently be ACTIVE. The player's name, position, and jersey number must be valid, and the newly created player's status must be ACTIVE. |
| Complete roster | `/api/manager/roster/` + `RosterManagement` | Include Released players who still reference the team. All players without an assigned slot must appear on the derived waiting list. |
| Five starting positions | `ActiveSlot` + SQL range/uniqueness constraints | Only ACTIVE players belonging to the team may be assigned to vacant slots. Requests involving occupied slots or already assigned players must be rejected without changing the lineup. |
| User favourites | Explicit POST / DELETE favourite operations | Adding a favourite must be idempotent and restricted to ACTIVE teams. Existing favourites must remain visible and removable regardless of team status. |
| Data persistence | Django ORM and versioned migrations | Eight SRS business tables, valid reference foreign keys, integer codes, CHECK constraints, and atomic lifecycle operations. |
| XML / SOAP | `/services/league.xml`, `/services/league.soap` | Use the same ORM data as the JSON endpoints, including the five starting positions and derived waiting list. |
| Original seed data | `python manage.py seed_demo` | Seven teams, five managers, 52 players, and 35 starting-position assignments. Re-running the command must not create duplicate records. |

The "direct team switching" and "overwriting an occupied starting position" behaviours from the original Java code are no longer migration targets. Assignment 1 explicitly requires rejecting existing manager appointments and starting-position conflicts, respectively. The corresponding tests have been updated to verify that the data remains unchanged after such requests are rejected.

Standard user registration, user profiles, administrator account management, and team detail and editing features are implemented according to the SRS. Announcements, auditing, administrator player management, weather integration, XML/SOAP, CSV, Docker, and CI are additional features. They do not replace any core SRS requirements.

See the [28 SRS Requirements Implementation and Acceptance Mapping](SRS_IMPLEMENTATION.md), [Architecture](ARCHITECTURE.md), [API Documentation](API.md), and [Testing Guide](TESTING.md).