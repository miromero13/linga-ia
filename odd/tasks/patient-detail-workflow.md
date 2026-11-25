# Patient Detail Workflow
Branch: local-demo-bootstrap
Feature: patient-detail-workflow

## Specs

1. **S1 — User request:** “En pacientes quiero que haya un boton de ver datos del paciente. Que abra otra vista que tenga una opcion de volver. Ahi se debe ver los signos vitales en un listado a la derecha y un boton de ver o asi que abra un modal para ver el registrado y a la derecha listado de su historial. Alli mismo que haya el boton de crear historial o consulta y lo mismo para los signos vitales para crear y asi.”

## Tasks

- T1 [S1] Add a patient detail route with back navigation and patient information. Route: frontend patient feature and router. Commit: pending.
- T2 [S1] Add patient-scoped vitals and consultation history lists, detail modal, and create actions reusing shadcn patterns. Route: frontend patient detail components and feature APIs. Commit: pending.
- T3 [S1] Add focused frontend coverage and run the frontend test/build checks. Route: frontend tests and verification. Commit: pending.

## Log

L1: En pacientes quiero que haya un boton de ver datos del paciente. Que abra otra vista que tenga una opcion de volver. Ahi se debe ver los signos vitales en un listado a la derecha y un boton de ver o asi que abra un modal para ver el registrado y a la derecha listado de su historial. Alli mismo que haya el boton de crear historial o consulta y lo mismo para los signos vitales para crear y asi.
L2: Implemented patient detail workflow: patient rows link to `/patients/:patientId`; the detail view has patient data, a back action, patient-scoped vital and consultation lists, a vital detail modal, and create actions for vitals and consultations. Focused detail tests passed 2/2; full frontend suite passed 21 tests; production build and `git diff --check` passed.
L3: User clarified: “Entonces borra la vista de consultas e historial clinico por favor.” Removed the standalone frontend consultations route, sidebar item, page, and obsolete tests; consultation history and creation remain inside the patient detail view. Frontend suite passed 18 tests after removal, with build and diff checks passing.
