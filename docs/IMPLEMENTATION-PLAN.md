# LINGAIA IMPLEMENTATION PLAN

Each sprint is an independent deliverable. The work proceeds from architecture and environment initialization to identity, clinical workflows, AI capabilities and production deployment.

| Sprint | Deliverable | Main dependencies |
|---|---|---|
| 0 | Architecture, new frontend foundation, backend foundation and CI | Current repository and prototype contracts |
| 1 | Authentication, RBAC, users, staff, patients and vital signs | Sprint 0 |
| 2 | Authenticated ASR and translation to Spanish | Sprint 1 permissions and patient/language data |
| 3 | Patient translation, glossary, TTS and bilingual clinical record | Sprint 2 AI adapters and Sprint 1 clinical identities |
| 4 | Appointments, reports, certificates, responsive UI and deployment | Sprints 1–3 |

## Rules for every sprint

- The backend is authoritative for authentication, authorization, ownership and validation.
- Every new route has API tests and every new screen has permission and failure-state coverage.
- Existing prototype behavior is preserved only when it is covered by a regression test and remains part of the approved scope.
- Clinical writes are transactional and auditable.
- AI output is provisional until validated by the authorized healthcare professional.
- A sprint is complete only when its acceptance criteria, tests, documentation and executable deliverable are available.
