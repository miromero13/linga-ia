# LingaIA

LingaIA is a clinical application foundation. Its current backend provides authentication and authorization alongside user, staff, patient, vital-sign, appointment, consultation, report, audit, and certificate route modules. The frontend is retained for the clinical workflows that are present in the repository.

The clinical translator backend is implemented as an optional, externally processed OpenAI Realtime WebRTC feature. It is unavailable unless configured and revision `0014_clinical_translator` is applied after `0013_retire_translation_perm`. It stores authorization/call metadata only; do not assume support or quality for any language without speaker validation. Local ASR, translation, and training remain retired.

## Local development

Sprint 0 keeps Docker, cloud deployment, and CI deferred. Use Python 3.12 or newer and Node.js with npm.

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Configure the backend's database, JWT, and audit-encryption settings in your local environment before starting it. JWT secrets must meet the configured minimum length; audit encryption and view keys are required, must differ, and the encryption key must be a valid Fernet key. Staging and production require secure cookies. To enable translator negotiation, configure `OPENAI_API_KEY`; optional settings are `OPENAI_REALTIME_MODEL` (default `gpt-realtime-2.1-mini`), `OPENAI_REALTIME_VOICE` (`marin`), `OPENAI_REALTIME_MAX_SESSION_SECONDS` (`300`), `OPENAI_REALTIME_IDLE_TIMEOUT_SECONDS` (`30`), `TRANSLATOR_CONTEXT_TTL_SECONDS` (`120`), and `TRANSLATOR_MAX_CALLS_PER_MINUTE` (`6`). A missing API key or invalid/out-of-range translator setting disables only translator availability; the application uses safe defaults for inactive settings and continues clinical startup. Maximum session is limited to 10–1800 seconds, idle timeout to 5–600 seconds (and no greater than maximum), context lease to 30–600 seconds, and calls to 1–60 per minute. Invalid values are not silently accepted or clamped. Never put secrets in source, logs, or checked-in environment files. Audio is processed externally; translation quality is unverified.

Check the health route:

```bash
curl http://127.0.0.1:8000/health
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend uses Vite, React, TypeScript, Tailwind CSS, shadcn/ui, and Zustand. Shared UI components are under `frontend/src/components/ui/`.

## Administrator datasets

Administrators can import language datasets from CSV UTF-8 files exported from Excel and download a blank CSV template. Quechua text pairs guide the clinical translator in both directions without training model weights or replacing translation with an exact stored phrase; a usable Quechua corpus is required, with no general-model fallback when references are missing. Aymara and Guaraní imports remain stored only. `audio_path` is optional metadata and is never fetched or sent to speech providers. See the [dataset API and CSV contract](docs/DATASETS.md) for backend details.

## Clinical data and security

Protected API routes rely on backend permission checks; frontend visibility is not an authorization control. Clinical records and audit data are not disposable development artifacts. Do not access, copy, or expose patient information, audit contents, credentials, or tokens when working on the project. Existing clinical modules, authentication, audit handling, database records, and migration history are retained.

## Verification

The translator appears inline below eligible vital-sign and consultation form headers when the server authorizes the patient and language. Select the speaker's language and use the single Grabar/Detener control; translation playback starts automatically when available. Audio is processed externally, and browser microphone permission is required. Availability, server authorization, and audio quality are not guaranteed; no manual browser/provider verification is implied by automated tests.

## Retired permission migration

Revision `0013_retire_translation_perm` removes only the obsolete translation permission and its role links. The current RBAC catalog no longer seeds it. Historical migrations are retained so existing clinical databases can still advance normally.

Before applying this revision, verify the configured database and current revision, and create a restricted, validated backup of only the targeted permission row and its role-link rows. Never use a clinical database dump for this cleanup. From `backend/`, inspect the revision with `.venv/bin/alembic current`; after the target and prerequisites are established, apply `.venv/bin/alembic upgrade 0013_retire_translation_perm`. Review any earlier pending clinical migrations separately rather than applying them as part of translator retirement.

Automatic downgrade is intentionally blocked: silently restoring default role grants would not preserve customized authorization. Recovery requires an explicit operator action restoring only the backed-up permission and its original role links, followed by an explicitly authorized revision restoration. It must not modify clinical tables or other permissions. Generated package metadata can be rebuilt from `backend/pyproject.toml` during a separately authorized package installation; it is not application source or a saved model.
