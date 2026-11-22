# SPRINT 1 — IDENTITY, USERS, STAFF AND PATIENTS

## Deliverable

A secured application where users sign in according to their role, administrators manage accounts and staff, administrative personnel register patients, and nursing personnel record vital signs.

## Scope

- HU-03 — Manage users, roles and login.
- HU-04 — Manage medical staff.
- HU-05 — Register patients.
- HU-06 — Register vital signs.

## Phase 1.1 — Authentication and session management

### Activities

1. Create user, role, permission, user-role and refresh-session tables.
2. Implement Argon2id password hashing.
3. Implement login, refresh-token rotation and logout endpoints.
4. Add current-user and token-validation dependencies.
5. Add account status checks and failed-login audit events.
6. Add frontend `auth-store.ts`, login form, session hydration and logout behavior.
7. Add `ProtectedRoute` and `PermissionRoute`.

### Existing files to use

- `backend/app/main.py` for router registration.
- `frontend/src/main.tsx` and `frontend/src/app/` from the Sprint 0 shell.
- `docs/ARCHITECTURE.md` for the authentication and RBAC rules.

## Phase 1.2 — RBAC and user administration

### Activities

1. Seed the initial roles and stable permission keys.
2. Implement user list, create, edit, deactivate and role assignment endpoints.
3. Add backend permission dependencies to every administration route.
4. Build users, roles and permission-aware navigation screens.
5. Ensure unauthorized direct URLs return an access-denied screen.
6. Record role changes and account deactivation in the audit table.

## Phase 1.3 — Staff management

### Activities

1. Create staff model with position, specialty and status.
2. Implement create, edit, deactivate, list and search operations.
3. Link staff profiles to user accounts when applicable.
4. Restrict writes to administrator permissions.
5. Add staff assignment selectors for future appointments and consultations.

## Phase 1.4 — Patient and vital-sign management

### Activities

1. Create patient model with origin, maternal language and background.
2. Add required-field, identity and duplicate validation.
3. Implement patient create, edit, search and detail views.
4. Create vital-sign records linked to a patient and date.
5. Implement nursing-only vital-sign writes and physician read access.
6. Show the latest vital signs when opening a clinical workflow.

## Verification

- Login, refresh, logout and inactive-user scenarios.
- Every role is denied access to unauthorized API routes and views.
- Duplicate patients are rejected without creating records.
- Patient and vital-sign data is preserved after rejected requests.
- Existing backend tests continue to pass.
- Frontend build and route-guard tests pass.

## Sprint acceptance criteria

- Each user sees only the functions allowed by the assigned role.
- Administrators can manage users, roles and staff.
- Administrative staff can register and search patients.
- Nursing staff can register vital signs.
- Physicians can read patient information and current vital signs.
