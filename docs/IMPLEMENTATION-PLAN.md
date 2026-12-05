# LingaIA implementation plan

## Current state

The current application retains authentication and authorization, users, staff, patients and vital signs, appointments, consultations, reports, audit handling, and certificates. Existing database records and migration history are retained. This plan does not claim that every clinical workflow is complete; refer to the current implementation for available behavior.

The optional clinical translator records microphone audio locally, then sends a completed recording through the staged turns API for transcription, text translation, and generated speech. No browser WebRTC/provider connection is used. The backend owns provider configuration and lifecycle; local ASR training/evaluation remain out of scope. Translator activation requires provider configuration and additive schema revision `0014_clinical_translator` after `0013_retire_translation_perm`; missing provider configuration must not disable the clinical application.

## Working principles

- The backend is authoritative for authentication, authorization, ownership, and validation.
- Preserve existing clinical records, audit handling, and migration history.
- Handle clinical changes using the existing transactional and audit procedures.
- Protect credentials, tokens, patient data, and audit contents; never copy sensitive data into development artifacts.
- Do not treat historical sprint plans or retired feature documentation as active setup instructions.

## Translator operations

Configure the backend's OpenAI credential and staged translator settings as documented in [`STAGED-SPEECH-TRANSLATION.md`](STAGED-SPEECH-TRANSLATION.md); never place credentials in frontend configuration. Text translation uses `gpt-6-luna`; speech recognition uses `gpt-transcribe`. Generated speech currently uses `gpt-4o-mini-tts` (`marin`, MP3), whose speech endpoint is officially deprecated after 2027-01-06; plan a compatible TTS migration before then. Quechua recognition/synthesis quality is experimental, and language quality is not validated. Recording reserves a turn, records locally, releases the microphone on stop, and submits JSON/base64; cancel discards the recording and releases the reservation. Activity heartbeats keep recording/processing leases alive. No audio or transcript is retained by the frontend after the interaction, and users are told audio is processed externally and voice is AI-generated. Apply any backend migration only after parent/operator target safeguards. Test with mocked frontend APIs using `cd frontend && npm test` and `cd frontend && npm run build`; do not claim live-provider or real audio quality proof without separately authorized evidence.

### Standalone administrative translator

The `Administrative staff` and `Administrator` roles have a **Traductor** menu entry at `/translator`. Choose Quechua, Aymara, or Guaraní in the full-width independent translation workspace, select who is speaking, then **Grabar → Detener → review recognition and translation → listen/repeat**. Each turn records locally and submits only after stop; cancellation discards it. This view does not require a patient, appointment, or clinical write permission. Other roles cannot create standalone contexts; clinical translator authorization remains separate.

This addition requires migration `0015_standalone_translator` after `0014_clinical_translator`, as well as the existing OpenAI configuration. The migration has not been applied by this change. Apply it only to an operator-confirmed database with the appropriate safeguards. Contexts retain only authorization/lifecycle metadata; owner tokens stay in browser memory and contexts are revoked when the view closes or the language changes. Audio is still processed externally; language quality is not validated.

## Deferred

Deployment, CI, and language-quality evaluation require separate validation.
