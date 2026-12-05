# Admin translator view

Implement an independent OpenAI translator view for Administrative staff.

## Specs
1. **S1** — "Traductor independiente"
   Add an independent translator entry visible to Administrative staff and Administrator (expanded by S3), with a standalone screen to start translation with OpenAI without linking it to a consultation or appointment.
2. **S2** — "que diga traductor netamente"
   The navigation and view must identify the feature plainly as “Traductor”.

3. **S3** — "PAra empezar la vista esta muy delgada, pone mas cosas alli trata de ocupar toda la vista y tambien debe funcionar para el rol admin, el principal"
   Expand the standalone view to use the available page width and useful recording/translation space. Enable Administrator in navigation, direct view access, creation and revalidation, preserving Administrative staff and clinical behavior.

## Allowed edit surfaces
backend/app/modules/translator/**
backend/tests/test_translator.py
frontend/src/app/app-shell.tsx
frontend/src/app/app-shell.test.tsx
frontend/src/features/translator/**
docs/IMPLEMENTATION-PLAN.md

## Tasks
- T1 — S1 — Backend implementation and automated checks complete; independent authorization proof blocked — route: worker — commit: aa31f81e (code evidence; existing verification status unchanged)
- T2 — S1-S2 — Frontend implementation, focused tests and build complete — route: worker — commit: 26978ef2 (code evidence; existing verification status unchanged)
- T3 — S1-S2 — BLOCKED historical verification: preparation failed twice; no retries for original verification — route: verifier — commit: aa31f81e,26978ef2 (code evidence; existing verification status unchanged)
- T4 — S1-S3 — DONE: full-width standalone workspace and Administrator creation/revalidation, menu/direct access; 39 backend and 25 frontend tests/build pass — route: worker — commit: aa31f81e,26978ef2 (code evidence; existing verification status unchanged)
- T5 — S3 — DONE: independent static review met S3/no blockers and 5 backend tests passed; independent UI runner unavailable, parent exact focused check passed 7 tests — route: verifier + parent — commit: 26978ef2 (code evidence; existing verification status unchanged)

## Log
- Conventional Commit packaging: source commits recorded per task; no source behavior was edited during packaging. Existing failed, blocked, excluded and unverified checks remain so; a commit is not a verification approval. Protected template excluded by explicit user decision. No push.
- L1 — Hola, revisa como hicimos lo de la traduccion usando el openai. Quiero que para el administrativo se vea una vista del tradcutor, que diga traductor netamente. Puedes?
- L2 — User selected: Traductor independiente — agregar una opción “Traductor” visible en su menú, con una pantalla propia para iniciar la traducción con OpenAI, sin asociarla a una consulta o turno.
- L3 — Backend worker initially used system Python without pytest. Parent found backend/.venv/bin/python and reproduced two mapper setup errors. One correction registered Consultation and added clinical preservation coverage. Worker observed 3 focused tests and 37 backend tests passing.
- L4 — Frontend worker observed RED (missing navigation), then 5 focused tests and production build passing; build reports a large-chunk warning. Parent observed full frontend suite: 8 files, 23 tests passing.
- L5 — Independent verifier preparation failed twice with `scratch must be an empty real directory under system temp, outside source`. No valid independent verdict was produced. No further automatic verifier attempts are authorized. Verification remains blocked, not passed.
- L6 — Migration 0015 is written but not applied to any user database. Real browser/microphone/OpenAI audio and remote hangup are not verified. Pre-existing unrelated edits preserved. No commits made because verification is incomplete and shared frontend files contain pre-existing changes.
- L7 — Risk: item 2 (standalone role authorization); item 3 (shared translator context validation); item 1 (schema nullability migration). Required independent verification is missing. Recovery decision: authorize one fresh read-only verifier attempt with one setup correction, covering isolated role/context and regression tests; alternatively stop with the work unverified.
- L10 — S3 implemented: Administrator and Administrative staff allowed in create/revalidation/menu/page. Standalone page fills available width and has prominent direction/record controls and translation output; clinical inline layout retained. No new migration. Worker skipped requested RED-first for new rules; correction added public Administrator context/get/heartbeat/mock-call/close/role-removal and frontend structural/role/preservation coverage. Worker checks: backend 5 focused/39 total, frontend 25 total, build pass with existing chunk warning. Parent job-4: 5 backend focused and 7 frontend focused pass. Independent verifier met S3 statically with no blockers and 5 backend tests; its UI scratch runner was unavailable (npm missing, correction scratch absent). Parent had already executed exact UI check successfully. No browser/real microphone/OpenAI or visual screenshot proof; no claims of such validation. Original S1-S2 unavailable independent proof remains historical and not retried, per user disposition "yo reviso". No commits or publishing; preserve unrelated edits.
- L9 — New user request: "PAra empezar la vista esta muy delgada, pone mas cosas alli trata de ocupar toda la vista y tambien debe funcionar para el rol admin, el principal". New authorized scope S3 is a full-width standalone view and Administrator access; not an authorization to retry the exhausted original verification. Existing main wrapper max-w-3xl and inline translator bar explain the narrow view. Preserve clinical compact rendering. No new schema migration required.
- L8 — User: "Aplica la migracion, yo reviso". Authorized applying only migration 0015 to the configured local database; user will review the feature. Parent confirmed PostgreSQL localhost:5432/lingaia at 0014, with both context links NOT NULL. Job-3 exited 0: validated private pg_dump archive at .git/migration-backups/pre-0015-20261204T213505Z.dump, applied exactly 0015, verified revision 0015_standalone_translator and both context links nullable. Context record count stayed 29 → 29. Independent feature verification remains missing; user authorization does not assert that it passed.
