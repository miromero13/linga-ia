# Sprint 2 — Speech Recognition and Translation to Spanish
Branch: sprint-2-speech-translation
Feature: speech-translation

## Specs

1. **S1 — User request:** “Ya, hacelo”
2. **S2 — Sprint deliverable:** “A secured consultation input workflow where the physician can speak Spanish, the patient can speak Quechua, Aymara or Guarani when supported by the selected model, and the physician can review the source transcription and Spanish translation.”
3. **S3 — Sprint scope:** “HU-07 — Transcribe the physician's voice.”; “HU-08 — Transcribe voice in an indigenous language.”; “HU-09 — Translate the patient's speech to Spanish.”
4. **S4 — Authenticated audio workflow:** “Define the authenticated WebSocket handshake and permission requirement `translations:use`.”; “Preserve the existing PCM framing and segmentation behavior.”; “Move WebSocket orchestration behind a dedicated AI router/service.”; “Add request/session correlation IDs without logging raw audio.”; “Add frontend recording state to a dedicated transient Zustand slice.”; “Display recording, connecting, processing, success and failure states.”
5. **S5 — Spanish physician transcription:** “Configure the Spanish ASR adapter and model settings.”; “Stream browser audio with the required sample rate and channel format.”; “Render partial and final transcription events in the consultation UI.”; “Show stable provider-independent errors to the user.”; “Measure transcription latency and record model version metadata.”
6. **S6 — Indigenous-language transcription:** “Define supported language codes and model capability metadata.”; “Establish the evaluation dataset and consent rules for native-speaker recordings.”; “Integrate or adapt the Whisper/MMS model path for Quechua, Aymara and Guarani.”; “Calculate WER by language using a repeatable evaluation command.”; “Expose model readiness and unsupported-language states in the UI.”
7. **S7 — Translation to Spanish:** “Add a translation provider interface and NLLB/provider adapter.”; “Implement `POST /translations` with source language, source text and model metadata.”; “Normalize translation errors and provider timeouts.”; “Display original text and Spanish translation side by side.”; “Measure and record the baseline chrF++ score.”
8. **S8 — Verification:** “Unauthenticated WebSocket and translation requests are rejected.”; “Unsupported languages return a stable client error.”; “Audio protocol errors do not create clinical records.”; “Original text and translation are clearly distinguished in the UI.”; “WER and chrF++ measurements are reproducible from documented datasets.”; “Existing `/transcribe` behavior remains covered by regression tests.”
9. **S9 — Sprint acceptance criteria:** “The physician sees transcription while speaking.”; “A supported indigenous-language recording produces source text.”; “The physician can read the Spanish translation.”; “AI failures are visible, actionable and do not silently persist data.”
10. **S10 — Architecture constraints:** “WebSocket connections receive a token during handshake and are closed when authentication, permission or token validity fails.”; “AI providers must be accessed through interfaces.”; “The clinical service must not depend directly on Whisper, NLLB or a specific TTS vendor.”; “Require physician validation before persisting the intervention.”

## Tasks

- T1 [S4, S8] Secure and extract the authenticated WebSocket/ASR transport while preserving the existing PCM protocol, segmentation, error contracts and regression tests. Route: backend transport, translations module, auth dependencies. Commit: `3f759c9`.
- T2 [S4, S5, S8, S9] Connect the frontend microphone flow to authenticated streaming with a transient Zustand recording slice, partial/final events, Spanish UI states and focused tests. Route: frontend transcription, stores, consultation input UI. Commit: `e2a43a5`.
- T3 [S5, S6, S8, S9] Define ASR language capability metadata, model/version and latency events, stable unsupported-language handling, and repeatable WER evaluation coverage for supported languages. Route: backend AI ASR, frontend language state, evaluation docs/tests. Commit: `e699257`.
- T4 [S7, S8, S9] Implement the protected `POST /translations` contract behind a provider interface, normalize failures/timeouts, and render original text plus Spanish translation without clinical persistence on failure. Route: backend translations, frontend translation UI, tests. Commit: pending.
- T5 [S7, S8] Add documented chrF++ baseline/evaluation command and reconcile Sprint 2 documentation with the delivered contracts and verification evidence. Route: evaluation, docs, tests. Commit: pending.
- T6 [S8, S9] Run the complete Sprint 2 verification: backend tests, frontend tests/build, authentication/permission checks, protocol regression checks and documented evaluation checks. Route: tests/docs. Commit: pending.

## Log

L1: Ya, hacelo
L2: Sprint 2 review confirmed that the repository already has live ASR coordination, PCM framing, segmentation, `/transcribe`, a Google translation coordinator, authentication dependencies and a frontend WebSocket helper. The current `/ws` and `/transcribe` paths are not protected, WebSocket orchestration remains in `backend/app/main.py`, `/translations` is an empty router, and the frontend still sends complete audio over HTTP instead of streaming.
L3: Implementation is authorized on branch `sprint-2-speech-translation`. Preserve stable routes, local PostgreSQL development, Spanish user-facing text, backend-authoritative permissions, and the existing Sprint 1 behavior.
L4: T1 completed in commit `3f759c9`. The live ASR WebSocket now uses backend-authoritative authentication and `translations:use`, `/transcribe` requires the same permission, transport orchestration lives in `backend/app/modules/translations/transport.py`, session/request IDs are logged without raw audio, and the existing health/protocol tests pass (`14 passed`).
L5: T2 completed in commit `e2a43a5`. The frontend now streams 16 kHz mono PCM chunks over the authenticated WebSocket, uses a dedicated transient Zustand recording store, renders connection/recording/processing/success/error states in Spanish, and preserves the complete-audio HTTP helper for regression compatibility. Frontend verification passed: 3 test files, 5 tests, and production build; Vite reported the existing chunk-size warning.
L6: T3 completed in commit `e699257`. ASR capabilities now declare supported Quechua/Aymara and explicitly unavailable Guaraní, `/translations/languages` exposes readiness behind `translations:use`, the frontend shows unavailable-language state, and the evaluation CLI accepts per-language model IDs while reports include model metadata. Focused backend verification passed (`18 passed`).
