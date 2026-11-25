# Appointment Clinical Actions
Branch: local-demo-bootstrap
Feature: appointment-clinical-actions

## Specs

1. **S1 — User request:** “En citas el adminitrador puede ver todas las citas, puede reprogramar y cancelar. Lo de reprogramar con motivo. Al doctor esa vista debe mostrarle un boton para ver los detalles del paciente y puede agregar la consulta pero solo de la vista actual, el enfermero lo mismo pero solo puede agregar los signos vitales de esa cita, luego se bloquea, solo se agrega una vez no es editable. El enfermero no ve detalles solo agregar, el medico si necesita ver detalles.”
2. **S2 — User clarification:** “De signos vitales solo en citas y que abra un modal. De consulta en los detalles del usuario y en citas, pero apenas apena se agregue en un lado debe desaparecer de ambos lados.”
3. **S3 — Decisions:** “Motivo separado”; “Solo citas asignadas”; clinical records are appointment-scoped and one-time per appointment where specified.

## Tasks

- T1 [S1, S3] Add appointment-scoped authorization and filtering for Administrator, Physician and Nurse, preserving Administrator reschedule/cancel authority. Route: backend roles, appointment service/router and tests. Evidence: assigned-staff backend test passed; Physician navigation permissions restricted by migration 0011; Nurse assignment added by migration 0012; local tests passed. Commit: uncommitted working tree.
- T2 [S1, S2, S3] Add separate reschedule reason, appointment-linked vital signs with one-record enforcement, and appointment-linked consultation uniqueness. Route: backend models, schemas, migration and tests. Evidence: backend tests passed; Alembic 0009 applied; live schema inspected. Commit: uncommitted working tree.
- T3 [S1, S2, S3] Update appointment and patient-detail UI actions, role-specific patient detail access, modal creation, and synchronized action visibility. Route: frontend appointment/patient detail pages and tests. Evidence: frontend tests and build passed; agenda now has day/week navigation, selectable calendar dates, and role-specific titles/actions. Commit: uncommitted working tree.
- T4 [S1, S2, S3] Run backend/frontend tests, migration checks and report independent verification availability. Route: verification. Evidence: backend 86 passed; frontend 18 passed; build, migration head and schema checks passed; independent safety-guard verification remains unavailable. Commit: uncommitted working tree.

## Log

L1: En citas el adminitrador puede ver todas las citas, puede reprogramar y cancelar. Lo de reprogramar con motivo. Al doctor esa vista debe mostrarle un boton para ver los detalles del paciente y puede agregar la consulta pero solo de la vista actual, el enfermero lo mismo pero solo puede agregar los signos vitales de esa cita, luego se bloquea, solo se agrega una vez no es editable. El enfermero no ve detalles solo agregar, el medico si necesita ver detalles.
L2: De signos vitales solo en citas y que abra un modal. De consulta en los detalles del usuario y en citas, pero apenas apena se agregue en un lado debe desaparecer de ambos lados.
L3: Motivo separado. Solo citas asignadas.
L4: Implemented appointment-linked clinical actions, protected patient-detail permission, role-specific agenda actions, migration 0009/0010, and local verification. Independent high-risk verification remains unavailable because the safety guard blocks protected environment access.
L5: Updated the appointment view so administrative users see “Citas” with management controls, while physicians and nurses see a read-only “Agenda”; both roles can switch between selectable day and week views.
L6: Replaced the left-side calendar with a compact top date toolbar: the selected date/week opens the calendar in a popover, and arrows move by day or week according to the active view.
L7: Physician access is now limited to an assigned scheduled appointment without a consultation; saving the consultation marks the appointment completed, returns to Agenda, and removes patient-detail access. Physician navigation excludes Pacientes and Personal clínico.
L8: Sidebar sections with no visible items are hidden. Nurses now see only Transcripción and Citas. Appointment states are scheduled (waiting for vitals), ready_for_consultation (vitals recorded; physician may consult), completed (consultation saved), and cancelled. Migration 0012 adds nurse assignment so the same appointment moves from nursing intake to physician consultation.
L9: Administrator versus Administrative staff responsibilities are documented in the implementation response, and appointment cancellation now requires a confirmation dialog showing the patient, date and reason before the destructive request is sent.
