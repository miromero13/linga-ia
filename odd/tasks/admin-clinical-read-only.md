# Administrator Clinical Read-Only Permissions
Branch: local-demo-bootstrap
Feature: admin-clinical-read-only

## Specs

1. **S1 — User request:** “El admin no puede agregar signos vitales ni historial de consultas. Solo ver, no crear. Y explicame para que sirven los usuarios y aparte el personal? Acaso no son lo mismo?”

## Tasks

- T1 [S1] Remove `vitals:write` and `consultations:write` from the Administrator role catalog and migrate the existing Administrator role associations. Route: backend RBAC service and Alembic migration. Commit: pending.
- T2 [S1] Verify backend authorization rejects Administrator clinical writes while preserving read access. Route: backend RBAC and clinical endpoint tests. Commit: pending.
- T3 [S1] Run complete applicable backend checks and report independent verification availability. Route: backend tests and verification. Commit: pending.

## Log

L1: El admin no puede agregar signos vitales ni historial de consultas. Solo ver, no crear. Y explicame para que sirven los usuarios y aparte el personal? Acaso no son lo mismo?
L2: Updated `DEFAULT_ROLES["Administrator"]` to retain clinical read permissions while excluding `vitals:write` and `consultations:write`; added migration `0008_admin_clinical_read_only` to remove those existing role associations. Focused authorization tests passed 8/8 and the complete backend suite passed 86 tests. The local database migration reached `0008_admin_clinical_read_only (head)`, but direct live permission inspection was blocked by the safety guard.
