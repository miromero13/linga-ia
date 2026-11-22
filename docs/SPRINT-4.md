# SPRINT 4 — OPERATIONS, REPORTS, RESPONSIVE UI AND DEPLOYMENT

## Deliverable

A deployable production candidate with appointment scheduling, reports, audit visibility, bilingual certificates, responsive screens, automated delivery and acceptance evidence from healthcare personnel.

## Scope

- HU-15 — Schedule appointments.
- HU-16 — Generate reports and consult the audit log.
- HU-17 — Issue bilingual medical certificates.
- HU-18 — Use the system on different devices.
- HU-19 — Deploy the system to the cloud.

## Phase 4.1 — Appointment management

### Activities

1. Create appointment model with status and cancellation reason.
2. Implement scheduling, rescheduling and cancellation operations.
3. Add a database constraint/service transaction preventing a physician double booking.
4. Add administrative scheduling screens and patient “My appointments” view.
5. Enforce ownership rules for patient appointment access.

### Existing files to use

- Staff and patient modules from Sprint 1.
- Consultation links from Sprint 3.
- RBAC dependencies and route guards from Sprint 1.

## Phase 4.2 — Reports and audit

### Activities

1. Add report queries by language, period and staff member.
2. Add dashboard totals based on transactional database queries.
3. Add paginated audit-log search with administrator-only access.
4. Mask sensitive values in logs and exports.
5. Verify report totals against database fixtures and known scenarios.

## Phase 4.3 — Bilingual certificates

### Activities

1. Define a versioned certificate template.
2. Generate a PDF from the closed consultation and validated bilingual intervention.
3. Include patient, physician, consultation, diagnosis and prescription data.
4. Record certificate generation in the audit log.
5. Restrict generation to authorized physicians and administrators.

## Phase 4.4 — Responsive and accessibility hardening

### Activities

1. Test primary routes at desktop, tablet and mobile breakpoints.
2. Improve form validation, keyboard navigation, focus states and contrast.
3. Verify recording controls and patient-facing content on touch devices.
4. Add loading, empty, forbidden and failure states to every primary screen.
5. Run browser checks for the critical role-specific workflows.

## Phase 4.5 — CI/CD, observability and cloud deployment

### Activities

1. Build versioned backend, frontend and worker containers.
2. Configure GitHub Actions for tests, builds, migrations and image publishing.
3. Add environment-specific secrets without committing credentials.
4. Configure database backup, health/readiness checks and structured logs.
5. Add model version tracking, latency metrics and provider error metrics.
6. Deploy to the selected cloud environment with rollback instructions.
7. Run acceptance tests with healthcare personnel and obtain Product Owner sign-off.

## Verification

- Double-booking attempts fail without changing stored appointments.
- Reports reconcile with database fixtures.
- Audit logs include role changes, clinical corrections and certificate generation.
- Certificates contain both language versions from the validated consultation.
- Primary workflows work on desktop, tablet and mobile.
- CI blocks deployment when tests, type checks, lint or builds fail.
- Deployment health checks and rollback procedure are demonstrated.

## Sprint acceptance criteria

- Appointments can be scheduled, rescheduled and cancelled safely.
- Administrators can consult reports and audit events.
- Authorized physicians can generate bilingual certificates.
- Primary screens are usable on the three required device types.
- A versioned cloud deployment is live, monitored and accepted by the Product Owner.
