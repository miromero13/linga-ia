# Secure audit storage and layout width
Branch: local-demo-bootstrap
Feature: secure-audit-and-layout

## Specs

1. **S1 — User request:** “La bitacora nunca se guarda en la base de datos, guardalo localmente encriptado, con una clave que hay que poner en el .env y la llave para verlo otra clave en el .env. Entendido?”
2. **S2 — User request:** “Y las vistas siguen mal, mas bien redujiste de reporte y eso ni debias cambiar, no quiero que el contenido de las otras vistas se vean angostas, ahorita se ven angostas encuentro porque y arreglalo, asi sea externo o interno”
3. **S3 — Security boundary:** The encryption key and the separate viewing key are environment configuration; backend authorization remains authoritative and viewing audit data requires both the existing permission and the configured viewing key.
4. **S4 — Preservation:** Do not change unrelated local working-tree edits, especially `backend/.env.example`, except for the authorized environment documentation needed by S1.
5. **S5 — User request:** “Hace una migracion para borrarla. En los .env ya agregue lo necesario asi que puedes borrar ese audit-storage.md”

## Tasks

- T1 [S1, S3] Replace database-backed audit persistence with encrypted local-file storage, configuration, read authorization and backend tests. Route: backend shared audit, reports service/router, config, dependencies and tests. Commit: pending.
- T2 [S1, S3, S4] Update local environment documentation and handle existing database audit artifacts without destructive changes outside the authorized local audit storage scope. Route: backend environment examples and docs. Commit: pending.
- T3 [S2] Diagnose and correct the actual layout-width constraint so operational views are not visually narrow; preserve the Reports reference view unless the shared layout fix requires an intentional update. Route: app shell, sidebar inset, page shells and frontend styles/tests. Commit: pending.
- T4 [S1, S2, S3, S4] Run focused and complete backend/frontend verification, including encryption, wrong-key rejection, permission checks, layout regression checks, build and diff checks. Route: tests and local verification. Commit: pending.
- T5 [S5] Drop the legacy `audit_events` table with a new Alembic migration, remove the unused ORM model and seeder reference, and delete the obsolete audit-storage documentation. Route: backend migration, shared model namespace, seeder and docs. Commit: pending.

## Log

L1: La bitacora nunca se guarda en la base de datos, guardalo localmente encriptado, con una clave que hay que poner en el .env y la llave para verlo otra clave en el .env. Entendido?

Y las vistas siguen mal, mas bien redujiste de reporte y eso ni debias cambiar, no quiero que el contenido de las otras vistas se vean angostas, ahorita se ven angostas encuentro porque y arreglalo, asi sea externo o interno
L2: Read-only exploration found that the current audit flow stages `AuditEventRecord` rows in `audit_events` through the caller transaction, while `/audit` reads and masks those rows. The frontend report and audit pages currently share `max-w-7xl`; the shell reserves a 16rem sidebar and the page width cap may compound the perceived narrowness, but runtime viewport evidence is still needed.
L3: T1 and T2 implementation completed: audit writes and reads use an encrypted local file with atomic locked access, separate `AUDIT_ENCRYPTION_KEY` and `AUDIT_VIEW_KEY`, header-only view-key transport, post-commit call sites, and operator documentation in `docs/AUDIT-STORAGE.md`. The legacy database audit model/migration remains untouched. Parent checks passed: backend 85 tests, frontend 19 tests, frontend build, compileall and diff check.
L4: T3 completed by adding `min-w-0` to the shared `SidebarInset`; the Reports page was restored to its prior `max-w-6xl` reference. T4 is blocked for delivery: independent high-risk verification could not run because the safety guard blocked access to guarded backend environment files. No independent tests or viewport check were observed.
L5: Hace una migracion para borrarla. En los .env ya agregue lo necesario asi que puedes borrar ese audit-storage.md
L6: T5 completed with migration `0007_drop_legacy_audit_events`; the legacy ORM model and seeder reference were removed and `docs/AUDIT-STORAGE.md` was deleted. Parent verification passed: backend 85 tests, compileall, diff check, Alembic upgrade to `0007_drop_legacy_audit_events`, and a live database inspection confirmed `audit_events` is absent.
