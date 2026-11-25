# Administrative and Clinical Account Separation
Branch: local-demo-bootstrap
Feature: admin-clinical-account-separation

## Specs

1. **S1 — User request:** “Los usuarios deberian ser el personal administrativo creo yo y el personal los de enfermeria y doctores. Entonces en usuarios no deberia seleccionar el rol, en personal medico si y ahi seleccionar el rol y todo lo necesario. En el sidebar que salga personal administrativo y personal medico o un texto mas resumido pero bueno. En ambos casos se le da la cuenta de acceso solo que en una se le pone su posicion y asi.”

## Tasks

- T1 [S1] Make user creation represent administrative accounts without a frontend role selector and enforce the administrative role in the backend user-create boundary. Route: users schema/router/service and frontend UsersPage. Evidence updated: creation now selects Administrator or Administrative staff; local tests passed. Commit: uncommitted working tree.
- T2 [S1] Make clinical staff creation provision a login account with a constrained Physician/Nurse role, professional position and specialty in one workflow. Route: staff schema/router/service and frontend StaffPage. Commit: pending.
- T3 [S1] Rename sidebar and page labels to distinguish administrative and clinical personnel, and add focused tests for account-role separation. Route: frontend navigation/pages and backend/frontend tests. Commit: pending.
- T4 [S1] Run backend/frontend verification and report any unavailable independent proof. Route: tests, build and migration-free verification. Commit: pending.

## Log

L1: Los usuarios deberian ser el personal administrativo creo yo y el personal los de enfermeria y doctores. Entonces en usuarios no deberia seleccionar el rol, en personal medico si y ahi seleccionar el rol y todo lo necesario. En el sidebar que salga personal administrativo y personal medico o un texto mas resumido pero bueno. En ambos casos se le da la cuenta de acceso solo que en una se le pone su posicion y asi.
L2: Users now create only Administrative staff accounts without a role field. Staff creation now requires email, password, and the constrained Physician/Nurse role plus professional position and specialty, provisioning the linked account in the same transaction. Sidebar labels are `Administrativo` and `Personal clínico`. Focused backend tests passed 6/6, full backend suite passed 86 tests, frontend suite passed 18 tests, build and diff checks passed. Independent high-risk verification remains unavailable because the safety guard previously blocked the verifier's guarded environment access.
L3: User clarified: “En el listado de personal administrativo solo deben listarse los admin, los enfermeros y doctores no.” The `/users` list and total now filter server-side to users with the `Administrative staff` role; clinical accounts are excluded. User-list tests and the full verification checks pass.
L4: User updated the requirement: “Entonces en la parte de personal administrativo debe crearse eligiendo uno de esos dos roles y en el listado debe mostrar a cual de los dos roles pertenece”. User creation now accepts only Administrator or Administrative staff, and the listing includes both administrative roles with their displayed role.
