# Local Demo Bootstrap — Full Reset and Seed
Branch: local-demo-bootstrap
Feature: local-demo-bootstrap

## Specs

1. **S1 — User request:** “Creaste todo el seeder, mal no? Yo no quiero crear nada manual, asi que borra todos los datos de la base de datos. Y haceme un seeder que tenga todo, desde crear el admin hasta poblar todos los datos.”
2. **S2 — Reset:** Clear all local application data while preserving the PostgreSQL schema and migration history; do not use migration downgrade or drop the database.
3. **S3 — Accounts:** Create deterministic local demo accounts for Administrator, Physician, Nurse and Administrative staff in one non-interactive seed command, with credentials printed clearly for local testing.
4. **S4 — RBAC:** Ensure the seeded Physician account has `translations:use` and the role catalog used by fresh migrations contains the same permission assignment.
5. **S5 — Demo domain data:** Seed staff profiles linked to their user accounts where applicable, three representative patients, and vital-sign records idempotently.
6. **S6 — Safety:** This reset is explicitly authorized for the local development database only; administrator and demo credentials are local test credentials, not production secrets.
7. **S7 — Verification:** Re-running the full seeder must not duplicate users, staff, patients, vital signs, roles or permissions; backend tests and a local database count check must pass.

## Tasks

- T1 [S4] Add `translations:use` to the canonical RBAC permission/Physician role catalog and migration coverage. Route: users service, migration, RBAC tests. Commit: `1e8e3a6`.
- T2 [S2, S3, S5, S6] Replace the split interactive/demo seed paths with one idempotent full local bootstrap that resets application rows, creates all demo accounts, links staff, and seeds patients/vitals. Route: backend/scripts, seed tests. Commit: `77668c2`.
- T3 [S2, S7] Execute the authorized reset against the local PostgreSQL database, run the full bootstrap twice, and verify deterministic counts and login permissions. Route: local database verification. Commit: `local execution`.
- T4 [S7] Run the complete backend/frontend verification and document the local credentials and bootstrap command. Route: tests/docs. Commit: pending.

## Log

L1: Creaste todo el seeder, mal no? Yo no quiero crear nada manual, asi que borra todos los datos de la base de datos. Y haceme un seeder que tenga todo, desde crear el admin hasta poblar todos los datos.
L2: The local database reset and full bootstrap are explicitly authorized for this development database. Preserve the schema and migration history; do not publish or modify production data.
L3: T1 completed in commit `1e8e3a6`: the Physician and Administrator catalogs now include `translations:use`, migration `0005_translation_permission` upgrades existing databases, and the RBAC regression test passes.
L4: T2 completed in commit `77668c2`: `backend/scripts/seed_demo.py` now resets application rows without dropping schema, creates four demo accounts, links three staff profiles, seeds three patients and three vital-sign records, prints credentials, and is repeatable in a SQLite isolation test.
L5: T3 completed against local PostgreSQL after applying migration `0005_translation_permission`: the bootstrap ran twice, both runs created 4 accounts, 3 staff, 3 patients and 3 vital-sign records, final database counts are users=4, roles=5, permissions=13, staff=3, patients=3, vitals=3, and Physician has `translations:use`.
L6: T4 verification passed: backend `72 passed` with 2 existing dependency deprecation warnings; frontend `6 passed` across 3 files; production build succeeded with the existing Vite chunk-size warning; Alembic is at `0005_translation_permission (head)`; `git diff --check` passed. Run `cd backend && .venv/bin/python scripts/seed_demo.py`. Credentials: `admin@lingaia.local / Admin123!`, `medico.demo@lingaia.local / Medico123!`, `enfermeria.demo@lingaia.local / Enfermeria123!`, `administrativo.demo@lingaia.local / Administrativo123!`.
