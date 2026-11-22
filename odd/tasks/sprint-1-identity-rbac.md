# Sprint 1 — Identity, RBAC, Staff, Patients and Vital Signs
Branch: main
Feature: identity-rbac

## Specs

1. **S1 — User request:** “Podemos hacer el sprint 1? Siguiendo la arquitectura. @docs/SPRINT-1.md @docs/ARCHITECTURE.md”
2. **S2 — Sprint deliverable:** “A secured application where users sign in according to their role, administrators manage accounts and staff, administrative personnel register patients, and nursing personnel record vital signs.”
3. **S3 — Sprint scope:** “HU-03 — Manage users, roles and login.”; “HU-04 — Manage medical staff.”; “HU-05 — Register patients.”; “HU-06 — Register vital signs.”
4. **S4 — Authentication:** “Implement login, refresh-token rotation and logout endpoints.”; “Implement Argon2id password hashing.”; “Add current-user and token-validation dependencies.”; “Add account status checks and failed-login audit events.”
5. **S5 — Authorization:** “The backend is authoritative. Every protected route must use a dependency such as `require_permission("patients:write")`; hiding a button in the frontend is only a usability feature and never an authorization control.”
6. **S6 — RBAC:** “Permissions are checked by stable keys, not by frontend labels.”; “Suggested initial roles: Administrator, Physician, Nurse, Administrative staff, Patient.”
7. **S7 — Clinical data:** “Create staff model with position, specialty and status.”; “Create patient model with origin, maternal language and background.”; “Create vital-sign records linked to a patient and date.”
8. **S8 — Frontend guards:** “Add `ProtectedRoute` and `PermissionRoute`.”; “Unauthorized direct URLs return an access-denied screen.”; “The current frontend is retained and migrated in place.”
9. **S9 — Verification:** “Login, refresh, logout and inactive-user scenarios.”; “Every role is denied access to unauthorized API routes and views.”; “Duplicate patients are rejected without creating records.”; “Patient and vital-sign data is preserved after rejected requests.”; “Existing backend tests continue to pass.”; “Frontend build and route-guard tests pass.”
10. **S10 — Constraints:** Stable API routes without URL versioning; no Docker or GitHub Actions CI; clinical records are not physically deleted by normal UI actions; sensitive actions require audit events.
11. **S11 — Local database:** “Nono, de una con postgresql, crea la base de datos local y dime que es para que yo lo ponga en el .env, dame el .env completo que debo escribir”

## Tasks

- T1 [S4-S5] Implement authentication, sessions, security dependencies and auth tests. Route: backend auth/core/db. Commit: `bd18a98`.
- T2 [S5-S6] Implement roles, permissions, seeds, user administration and audit tests. Route: backend users/auth. Commit: `bd18a98`.
- T3 [S7] Implement staff management and permissions. Route: backend staff. Commit: `8b86c01`.
- T4 [S7-S9] Implement patients and vital signs with validation and role enforcement. Route: backend patients. Commit: `8b86c01`.
- T5 [S8-S9] Implement frontend login, session hydration, route guards and access-denied flows. Route: frontend auth/app. Commit: `cdcd7af`.
- T7 [S2-S3] Build users and staff operational screens against the protected API. Route: frontend users/staff. Commit: `cdcd7af`.
- T8 [S2-S3] Build patient registration/search and vital-sign operational screens against the protected API. Route: frontend patients/vitals. Commit: `cdcd7af`.
- T6 [S9] Run Sprint 1 verification and reconcile documentation. Route: tests/docs. Commit: `docs: document Sprint 1 setup and evidence` (final docs commit).


## Log

L1: Podemos hacer el sprint 1? Siguiendo la arquitectura. @docs/SPRINT-1.md @docs/ARCHITECTURE.md
L2: Sprint 1 implementation is authorized on the existing main branch. Preserve the stable route policy and local-only development constraints from Sprint 0.
L3: The local database was created as PostgreSQL database `lingaia`, owned by local role `ilseromero`; the backend default and Alembic URL now target `postgresql+psycopg://ilseromero@localhost:5432/lingaia`, and migration `0001_identity_auth` was applied successfully.
L4: Delivery strategy: functionality-based work-unit commits, with backend auth/RBAC as the first slice (`bd18a98`), clinical staff/patients as the second slice (`8b86c01`), frontend authentication and clinical workflows as the third slice (`cdcd7af`), and all Sprint 1 documentation in one final docs commit. The backend slices are intentionally cohesive units rather than file-type splits.
L5: The initial frontend guard implementation exposed that the Sprint 1 operational screens were still placeholders; the final frontend slice includes session state, API refresh handling, route guards, navigation, users/staff screens, patient registration/search and vital-sign workflows with focused UI tests.
L6: Independent security verification found the published default JWT secret unsafe for delivery. Commit `bd18a98` requires a configured JWT secret of at least 32 characters, loads local `.env` values, requires secure cookies outside development, adds regression tests, and includes the interactive local administrator bootstrap command.
