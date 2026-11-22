# Sprint 0 — Local Architecture and Foundation
Deliverable: local architecture baseline, incremental frontend foundation, modular backend baseline, and documented local workflow.
Branch: sprint-0-foundation

## Specs

1. **S1 — Local foundation:** “Ya, hace el sprint 0.”
2. **S2 — Local-only execution:** Sprint 0 must not implement Docker or GitHub Actions CI; those remain deferred to the final deployment sprint.
3. **S3 — Incremental frontend:** The existing Vite/React frontend is refactored in place; the current microphone/ASR behavior is preserved.
4. **S4 — Stable API routes:** The backend uses stable routes without URL versioning.
5. **S5 — Existing behavior:** Existing ASR and health behavior must remain covered by tests.

## Tasks

- T1 [S1-S5] Establish the local backend foundation and stable route structure. Commit: `8a0542d`.
- T2 [S1-S3] Refactor the frontend shell in place while preserving the ASR flow. Commit: `ecd378f`.
- T3 [S1-S5] Document and verify the local developer workflow. Commit: `docs: document architecture and sprint roadmap` (final docs commit).

## Log

L1: Ya, hace el sprint 0.
L2: Sprint 0 was executed locally. Docker and GitHub Actions CI were intentionally deferred to Sprint 4.
L3: Backend verification: 43 tests passed; only existing dependency deprecation warnings remain.
L4: Frontend verification: build and lint completed successfully; lint reports existing shadcn Fast Refresh and effect warnings.
L5: The existing frontend was refactored in place; the microphone/ASR flow was preserved and extracted into transcription feature modules.
L6: Human correction: the initial partial refactor did not match docs/ARCHITECTURE.md and was corrected by adding the documented backend composition, db, shared, ai and domain-module boundaries plus the documented frontend app, stores and shared-client boundaries.
L7: Final verification: 43 backend tests passed; Alembic local SQLite upgrade completed; frontend build and lint passed with non-blocking generated shadcn warnings; git diff check passed.
L8: Follow-up correction: the duplicate backend ASR locations were removed by moving the implementation to `backend/app/ai/asr/` and updating application/tests/documentation imports; the old `backend/app/asr/` directory no longer exists.
