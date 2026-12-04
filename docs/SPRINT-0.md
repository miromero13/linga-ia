# SPRINT 0 — ARCHITECTURE AND FOUNDATION

> Historical sprint record. Local speech recognition, translation and training have been retired. For current setup and architecture, use `README.md` and `docs/ARCHITECTURE.md`.

## Deliverable

A local project foundation with the approved system architecture, the existing Vite/React frontend prepared for incremental refactoring, a backend modularization plan, and local execution instructions.

## Scope

- HU-01 — Document the intercultural care flow.
- HU-02 — Prepare the working environment.

## Phase 0.1 — Architecture baseline

### Activities

1. Review `docs/ARCHITECTURE.md` and `docs/USER-STORIES.md`.
2. Confirm the bounded contexts: authentication, users, staff, patients, consultations, AI, appointments, reports and certificates.
3. Define stable API routes without URL versioning.
4. Define PostgreSQL as the system of record and the migration policy with Alembic.
5. Define the permission vocabulary and role matrix before implementing screens.
6. Document environment variables, local ports, service dependencies and deployment assumptions.

### Existing files to use

- `docs/ARCHITECTURE.md`
- `docs/USER-STORIES.md`
- `README.md`
- `backend/app/main.py`
- `backend/pyproject.toml`
- `frontend/package.json`

## Phase 0.2 — Backend foundation

### Activities

1. Create the backend application/core/db/shared module boundaries described in the architecture.
2. Add configuration loading from environment variables.
3. Add SQLAlchemy session management and the first Alembic migration.
4. Preserve `/health` and the current ASR endpoints while introducing stable routes for new modules.
5. Add a standard API error response and request correlation ID.

### Existing backend integration

- Preserve ASR transport and model code under `backend/app/ai/asr/`.
- Keep `backend/app/main.py` as the application entry point, refactoring it into routers and dependencies.
- Preserve existing tests under `backend/tests/` and add regression tests for `/health` and `/transcribe`.

## Phase 0.3 — Frontend initialization

### Activities

1. Refactor the existing frontend incrementally instead of deleting and recreating it.
2. Keep the current microphone and ASR behavior while moving it into feature modules.
3. Use the installed Vite, React, TypeScript, Tailwind CSS, shadcn/ui and Zustand foundation.
4. Configure the app shell, theme, notifications and API client boundaries.
5. Add `.env.example` with the backend URL and WebSocket URL.
6. Add local lint, typecheck, build and test scripts.
7. Create the first public health/status screen and an empty authenticated shell.

### Existing frontend integration

- The current `frontend/src/` will be refactored in place by feature boundaries.
- Preserve and test the existing API contract and audio behavior before extending it.
- Preserve `frontend/.env` and local secrets; never commit them.
- The shadcn/ui components already installed in `frontend/src/components/ui/` are the shared UI catalog.

## Phase 0.4 — Local developer workflow

### Activities

1. Document the local commands for backend, frontend and database migrations.
2. Define the required environment variables in `.env.example` files.
3. Add local scripts for tests, lint, type checking and production builds.
4. Verify that the project runs locally without undocumented manual steps.
5. Defer Docker, cloud deployment and GitHub Actions CI until the final deployment phase.

## Sprint acceptance criteria

- Architecture and initial backlog are approved.
- The project starts locally with documented commands for backend, database and frontend.
- The existing frontend uses the Vite/React/shadcn/ui/Zustand foundation without being deleted.
- Local lint, build and tests can be executed manually.
- Docker, cloud deployment and GitHub Actions CI are not part of this sprint.
- Existing ASR functionality has no regression.
- The next sprint can implement authentication without restructuring the project again.
