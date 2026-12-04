# LingaIA architecture

## Current scope

LingaIA currently contains a FastAPI clinical application and a Vite/React frontend. The backend composes health, authentication, users, staff, patients, appointments, consultations, reports, and certificates routers. Patient routes include vital-sign operations. Authentication, permission checks, audit handling, database models, and migration history remain part of the project.

There is no current translator. Local ASR, translation, speech synthesis, model training, and evaluation workflows are retired; a future translator is deferred and is not part of this implementation.

## Application boundaries

The backend's `app/main.py` creates the FastAPI application and installs CORS middleware. `app/api/router.py` composes the retained route modules. `app/core/` contains configuration, security, dependencies, and error handling. `app/db/` contains database integration and migration history. `app/modules/` contains the clinical and identity modules listed above.

The frontend remains the browser application for the available clinical workflows. Its authenticated routes and permission-aware navigation are the user-interface boundary; backend authorization remains authoritative.

## Authentication, authorization, and privacy

The backend provides login, refresh, logout, and current-user routes. Protected operations use backend permission checks. Existing role and permission definitions are retained; this description does not add or change permissions or assert that every planned role workflow is implemented.

JWT configuration requires a sufficiently long secret. Audit encryption and view keys are required, must differ, and the encryption key must be valid. Secure cookies are required outside local development. Do not store credentials, tokens, or clinical data in frontend local storage. Logs must not contain credentials, tokens, or raw clinical information. Audit contents and patient records are sensitive and must not be copied into development artifacts.

Clinical data changes must continue to follow the existing transactional and audit procedures. Preserve patient and clinical records and migration history; routine user-interface actions must not physically delete clinical records.

## Local setup

The backend requires Python 3.12 or newer. Install its declared development extras with `python -m pip install -e '.[dev]'` from `backend/`, configure the required database, JWT, and audit settings locally, then start the app with the project's normal Uvicorn entry point. The frontend is a Vite/React application started from `frontend/` using its npm development script. Keep local secrets outside version control.

## Deferred work

Deployment, CI, and any future translator design or implementation are deferred. No model provider, translator API, model configuration, training procedure, or evaluation command is currently supported or implied by this architecture.
