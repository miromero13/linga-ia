# LingaIA implementation plan

## Current state

The current application retains authentication and authorization, users, staff, patients and vital signs, appointments, consultations, reports, audit handling, and certificates. Existing database records and migration history are retained. This plan does not claim that every clinical workflow is complete; refer to the current implementation for available behavior.

The optional clinical translator backend uses server-owned OpenAI Realtime WebRTC negotiation. Local ASR, translation, model training, and evaluation remain retired. Translator activation requires provider configuration and additive schema revision `0014_clinical_translator` after `0013_retire_translation_perm`; missing provider configuration must not disable the clinical application.

## Working principles

- The backend is authoritative for authentication, authorization, ownership, and validation.
- Preserve existing clinical records, audit handling, and migration history.
- Handle clinical changes using the existing transactional and audit procedures.
- Protect credentials, tokens, patient data, and audit contents; never copy sensitive data into development artifacts.
- Do not treat historical sprint plans or retired feature documentation as active setup instructions.

## Translator operations

Configure `OPENAI_API_KEY` to enable the translator. Optional settings: `OPENAI_REALTIME_MODEL` (`gpt-realtime-2.1-mini`), `OPENAI_REALTIME_VOICE` (`marin`), `OPENAI_REALTIME_MAX_SESSION_SECONDS` (`300`), `OPENAI_REALTIME_IDLE_TIMEOUT_SECONDS` (`30`), `TRANSLATOR_CONTEXT_TTL_SECONDS` (`120`), and `TRANSLATOR_MAX_CALLS_PER_MINUTE` (`6`). Values are bounded; invalid translator configuration disables this feature without preventing clinical startup. No secret values belong in environment examples or source. A persisted call reservation precedes provider negotiation; rate limiting, admission blocking, lease/permission revalidation, watchdog and shutdown/logout hangup are best-effort and retain unconfirmed calls as blocked. Audio is processed externally, and Quechua/Aymara/Guaraní quality is not validated. Apply migration only after parent/operator target safeguards. Manual browser, microphone, provider, logout, revocation and actual remote hangup checks remain required; no such proof is claimed here.

### Standalone administrative translator

The `Administrative staff` and `Administrator` roles have a **Traductor** menu entry at `/translator`. Choose Quechua, Aymara, or Guaraní in the full-width independent translation workspace, then use the existing record/stop controls to translate to or from Castellano. This view does not require a patient, appointment, or clinical write permission. Other roles cannot create standalone contexts; clinical translator authorization remains separate.

This addition requires migration `0015_standalone_translator` after `0014_clinical_translator`, as well as the existing OpenAI configuration. The migration has not been applied by this change. Apply it only to an operator-confirmed database with the appropriate safeguards. Contexts retain only authorization/lifecycle metadata; owner tokens stay in browser memory and contexts are revoked when the view closes or the language changes. Audio is still processed externally; language quality is not validated.

## Deferred

Deployment, CI, and language-quality evaluation require separate validation.
