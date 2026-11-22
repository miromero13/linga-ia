# LINGAIA SYSTEM ARCHITECTURE

## 1. Purpose and scope

LingaIA will evolve from the current ASR prototype into a modular healthcare platform for intercultural care. The target system will support:

- Authentication and role-based access control (RBAC).
- Management of users, healthcare staff and patients.
- Clinical appointments, consultations and bilingual records.
- Speech recognition, translation and text-to-speech workflows.
- Audit logging, reports, responsive access and cloud deployment.

The architecture separates the web client, application API, asynchronous AI services and persistent data so that medical workflows remain available even when a model provider is unavailable.

## 2. Target architecture

```text
+-----------------------+       HTTPS / WebSocket       +------------------------+
| React + Vite frontend | <----------------------------> | FastAPI backend        |
| shadcn/ui             |                               | Auth, RBAC, clinical API|
| Zustand               |                               | WebSocket orchestration |
+-----------+-----------+                               +-----------+------------+
            |                                                       |
            |                                                       +--> PostgreSQL
            |                                                       +--> Redis (optional)
            |                                                       +--> Object storage
            |                                                       +--> AI services
            |                                                            - ASR
            |                                                            - MT
            |                                                            - TTS
            v
      Browser storage
      (access token only through the selected secure strategy;
       no clinical records in local storage)
```

## 3. Backend architecture

### 3.1 Recommended stack

- **Framework:** FastAPI.
- **Language:** Python.
- **Validation:** Pydantic/Pydantic Settings.
- **ORM and migrations:** SQLAlchemy 2 + Alembic.
- **Database:** PostgreSQL.
- **Authentication:** OAuth2-compatible bearer access tokens using JWT, with refresh-token rotation.
- **Password hashing:** Argon2id.
- **Testing:** pytest and HTTP-level API tests.
- **Deployment:** Docker containers behind a reverse proxy.

The existing ASR and WebSocket foundation remains under the AI/transport layer and should be moved behind authenticated application routes as clinical features are introduced.

### 3.2 Backend modules

```text
backend/app/
├── main.py                    # Application factory and middleware
├── api/                       # Router composition and transport entry points
├── core/
│   ├── config.py              # Environment configuration
│   ├── security.py            # Hashing, JWT and token validation
│   ├── dependencies.py        # Current-user and permission dependencies
│   └── errors.py              # API error contracts
├── db/
│   ├── session.py             # Database session management
│   ├── base.py                # Declarative model registry
│   └── migrations/            # Alembic migrations
├── modules/
│   ├── auth/                  # Login, refresh, logout and sessions
│   ├── users/                 # Users, roles and permissions
│   ├── staff/                 # Medical, nursing and administrative staff
│   ├── patients/              # Patient identity and language data
│   ├── appointments/          # Scheduling and conflict validation
│   ├── consultations/         # Consultation and clinical record
│   ├── translations/          # Translation, glossary and validation
│   ├── reports/               # Reports and audit queries
│   └── certificates/          # Bilingual PDF generation
├── ai/
│   ├── asr/                   # Whisper/MMS adapters and streaming
│   ├── translation/            # NLLB/provider adapters
│   ├── tts/                   # Text-to-speech adapters
│   └── metrics/               # WER, chrF++ and latency measurements
└── shared/
    ├── schemas.py             # Shared API schemas
    ├── pagination.py
    └── audit.py
```

Each module should expose four boundaries:

1. `router.py`: HTTP/WebSocket transport only.
2. `schemas.py`: request and response contracts.
3. `service.py`: business rules and transactions.
4. `repository.py`: persistence queries.

AI providers must be accessed through interfaces. The clinical service must not depend directly on Whisper, NLLB or a specific TTS vendor.

## 4. Core data model

The first production migration should include these entities:

- `users`: identity, password hash, status, staff link and timestamps.
- `roles`: role name and description.
- `permissions`: stable permission key and description.
- `role_permissions`: many-to-many role authorization.
- `user_roles`: user-to-role assignment.
- `staff`: professional profile, position and specialty.
- `patients`: identity, origin, maternal language and background.
- `appointments`: patient, staff member, date, status and conflict constraints.
- `consultations`: appointment, vital signs, diagnosis, prescription and evolution.
- `interventions`: original text, translated text, language, validation status and version.
- `glossary_terms`: source term, target language, validated translation and validator.
- `audit_events`: actor, action, resource, result, timestamp and request metadata.

Patient and clinical records must not be physically deleted by normal UI actions. A deactivation/status transition and an audit event should be used instead.

## 5. Authentication and authorization

### 5.1 Authentication flow

1. The user submits credentials to `POST /auth/login`.
2. The backend verifies the Argon2id password hash and inactive-user status.
3. The backend issues a short-lived access token and a rotating refresh token.
4. The frontend keeps the authenticated session in a Zustand auth store and refreshes before expiration.
5. Every API request sends `Authorization: Bearer <access-token>`.
6. `POST /auth/refresh` rotates the refresh token and returns a new access token.
7. Logout revokes the refresh-token family and clears the frontend session.

The production implementation should prefer an `HttpOnly`, `Secure`, `SameSite` refresh-token cookie. Access tokens must have a short lifetime, issuer/audience claims and a unique token identifier. No password, refresh token or clinical data may be stored in `localStorage`.

### 5.2 RBAC model

Permissions are checked by stable keys, not by frontend labels. Examples:

```text
users:read              users:write              users:deactivate
staff:read              staff:write
patients:read           patients:write
vitals:write            consultations:read       consultations:write
translations:use        translations:validate   glossary:write
appointments:read      appointments:write
reports:read            audit:read
certificates:write
```

Suggested initial roles:

| Role | Main permissions |
|---|---|
| Administrator | Users, roles, staff, reports, audit and full operational configuration |
| Physician | Patients, consultations, translations, glossary validation and certificates |
| Nurse | Patient lookup and vital-sign registration |
| Administrative staff | Patient registration, staff lookup and appointments |
| Patient | Own profile, own appointments and patient-facing instructions |

The backend is authoritative. Every protected route must use a dependency such as `require_permission("patients:write")`; hiding a button in the frontend is only a usability feature and never an authorization control.

### 5.3 API access rules

- Unauthenticated routes: health check, login and token refresh.
- Authenticated routes: all users, patients, staff, appointments, consultations, AI and reports.
- Ownership rules are applied after permission checks. For example, patients can read only their own appointments.
- Sensitive actions require an audit event: login failure, user deactivation, role change, clinical correction, translation validation, certificate generation and report export.
- WebSocket connections receive a token during handshake and are closed when authentication, permission or token validity fails.

## 6. Frontend architecture

### 6.1 Target stack

- **Build tool:** Vite.
- **UI:** React + TypeScript.
- **Component system:** shadcn/ui with Tailwind CSS.
- **State:** Zustand.
- **Routing:** React Router.
- **Server state:** TanStack Query.
- **Forms:** React Hook Form + Zod.
- **Testing:** Vitest, Testing Library and Playwright for critical flows.

The current frontend is a Vite/React application. Sprint 0 keeps it running and refactors it incrementally into the target application shell; destructive recreation is not required.

### 6.2 Frontend modules

```text
frontend/src/
├── app/
│   ├── router.tsx             # Route tree and lazy-loaded screens
│   ├── providers.tsx          # Query, theme and notification providers
│   └── app-shell.tsx          # Authenticated layout
├── components/
│   └── ui/                    # shadcn/ui components
├── features/
│   ├── auth/                  # Login, session and route guards
│   ├── users/                 # User and role administration
│   ├── patients/              # Patient registration and search
│   ├── consultations/         # Clinical consultation workflow
│   ├── translation/           # Voice, text, translation and TTS UI
│   ├── appointments/          # Scheduling
│   └── reports/               # Reports and audit views
├── lib/
│   ├── api-client.ts          # HTTP client and error normalization
│   ├── websocket-client.ts    # Authenticated AI stream client
│   ├── permissions.ts         # UI permission helpers
│   └── schemas.ts             # Shared frontend validation
├── stores/
│   ├── auth-store.ts          # User, session and permissions
│   └── ui-store.ts            # Non-server UI state only
└── styles/
    └── globals.css
```

Zustand stores must not become a second database. Server entities belong in TanStack Query cache; Zustand is reserved for session state, transient recording state, selected language and UI preferences.

### 6.3 Frontend authentication and route restriction

- `PublicRoute` redirects authenticated users away from login.
- `ProtectedRoute` verifies that a valid session exists before rendering the application shell.
- `PermissionRoute` verifies one or more permission keys before loading a view.
- Navigation items are filtered using the same permission keys used by the view guards.
- Unauthorized API responses (`401`) clear the session or trigger refresh; forbidden responses (`403`) render an access-denied state and do not silently retry.
- Direct URL navigation must be guarded. Removing a menu item is not sufficient.
- Patient routes apply ownership filtering in the API and should not trust an ID supplied by the browser.

Example route policy:

```text
/login                         public
/dashboard                     authenticated
/admin/users                   users:read
/admin/roles                   users:write
/staff                         staff:read
/patients                      patients:read
/patients/new                  patients:write
/consultations/:id             consultations:read
/consultations/:id/edit        consultations:write
/translation                   translations:use
/glossary                      glossary:write
/appointments                  appointments:read
/reports                       reports:read
/audit                         audit:read
```

## 7. AI and clinical workflow

The consultation workflow should be explicit and traceable:

1. Select patient and language.
2. Authenticate the physician and verify `translations:use`.
3. Capture or receive audio through an authenticated WebSocket.
4. Produce source transcription with model/version metadata.
5. Translate using the configured glossary before the general translation fallback.
6. Show original and translated text to the physician.
7. Require physician validation before persisting the intervention.
8. Optionally translate physician instructions back to the patient and synthesize audio.
9. Save all versions, corrections, model versions and validation events in the consultation record.

AI failures must show an actionable state and must never create a partially validated clinical record.

## 8. Cross-cutting requirements

- A stable API namespace without URL versioning; breaking changes require coordinated frontend/backend releases.
- Structured logging with request and correlation IDs; never log passwords, tokens or raw clinical audio.
- HTTPS in every non-local environment.
- CORS restricted to configured frontend origins.
- Database transactions around clinical writes and appointment conflict checks.
- Automated migrations and backups before production deployment.
- Health and readiness endpoints separated for deployment monitoring.
- CI checks: backend tests, frontend typecheck/lint/build, migration validation and security checks.

## 9. Frontend migration plan

The existing frontend is retained and migrated in place:

1. Keep the current Vite/React entry point and working microphone/ASR flow.
2. Install the target stack: shadcn/ui, Tailwind CSS, Zustand, React Router, TanStack Query, React Hook Form and Zod.
3. Create the `app/`, `features/`, `stores/` and `lib/` boundaries.
4. Move feature behavior out of the root `App.tsx` without changing its public behavior.
5. Implement the app shell, authentication flow and route/permission guards before clinical screens.
6. Reconnect the existing transcription contract through the shared API and WebSocket clients.
7. Add clinical modules incrementally by sprint, with tests for every permission boundary.
8. Run local lint, build and tests after each migration slice.

No frontend deletion or destructive reset is required.

## 10. Delivery sequence

1. Architecture baseline and repository conventions.
2. Authentication, users, roles and permission enforcement.
3. Staff, patients and vital signs.
4. Consultation and bilingual intervention persistence.
5. ASR, translation, glossary and TTS adapters.
6. Appointments, reports, audit and certificates.
7. Responsive hardening, CI/CD, deployment and acceptance testing.
