# LingaIA implementation plan

## Current state

The current application retains authentication and authorization, users, staff, patients and vital signs, appointments, consultations, reports, audit handling, and certificates. Existing database records and migration history are retained. This plan does not claim that every clinical workflow is complete; refer to the current implementation for available behavior.

There is no current translator. Local ASR, translation, model training, and evaluation are retired. A future translator is deferred and has no implementation, API, provider, or model configuration in this plan.

## Working principles

- The backend is authoritative for authentication, authorization, ownership, and validation.
- Preserve existing clinical records, audit handling, and migration history.
- Handle clinical changes using the existing transactional and audit procedures.
- Protect credentials, tokens, patient data, and audit contents; never copy sensitive data into development artifacts.
- Do not treat historical sprint plans or retired feature documentation as active setup instructions.

## Deferred

Future feature planning, deployment, and CI require separate authorization and current implementation review. No translator, ASR, training, or model-evaluation work is scheduled by this document.
