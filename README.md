# LingaIA

LingaIA is a clinical application foundation. Its current backend provides authentication and authorization alongside user, staff, patient, vital-sign, appointment, consultation, report, audit, and certificate route modules. The frontend is retained for the clinical workflows that are present in the repository.

There is no current translator or local ASR, translation, or training workflow. A future translator is deferred; this project does not currently provide one.

## Local development

Sprint 0 keeps Docker, cloud deployment, and CI deferred. Use Python 3.12 or newer and Node.js with npm.

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Configure the backend's database, JWT, and audit-encryption settings in your local environment before starting it. JWT secrets must meet the configured minimum length; audit encryption and view keys are required, must differ, and the encryption key must be a valid Fernet key. Staging and production require secure cookies. Do not commit secrets or real environment files.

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

## Clinical data and security

Protected API routes rely on backend permission checks; frontend visibility is not an authorization control. Clinical records and audit data are not disposable development artifacts. Do not access, copy, or expose patient information, audit contents, credentials, or tokens when working on the project. Existing clinical modules, authentication, audit handling, database records, and migration history are retained.

## Verification

This removal stage does not request automated tests. Consult the current task instructions for any specifically authorized verification; do not infer that a historical command or workflow still applies.
