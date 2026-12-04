# SPRINT 2 — SPEECH RECOGNITION AND TRANSLATION TO SPANISH

> Retired feature / historical sprint record. The local speech and translation implementation described below is no longer available; these are not current setup instructions.

## Deliverable

A secured consultation input workflow where the physician can speak Spanish, the patient can speak Quechua, Aymara or Guarani when supported by the selected model, and the physician can review the source transcription and Spanish translation.

## Scope

- HU-07 — Transcribe the physician's voice.
- HU-08 — Transcribe voice in an indigenous language.
- HU-09 — Translate the patient's speech to Spanish.

## Phase 2.1 — Authenticated audio workflow

### Activities

1. Define the authenticated WebSocket handshake and permission requirement `translations:use`.
2. Preserve the existing PCM framing and segmentation behavior.
3. Move WebSocket orchestration behind a dedicated AI router/service.
4. Add request/session correlation IDs without logging raw audio.
5. Add frontend recording state to a dedicated transient Zustand slice.
6. Display recording, connecting, processing, success and failure states.

### Existing backend integration

- Reuse `backend/app/ai/asr/live.py`.
- Reuse `backend/app/ai/asr/segmentation.py`.
- Reuse the protocol constants and session behavior currently in `backend/app/main.py`.
- Preserve `backend/tests/test_segmentation.py`, ASR tests and existing health/transcription tests.

## Phase 2.2 — Spanish physician transcription

### Activities

1. Configure the Spanish ASR adapter and model settings.
2. Stream browser audio with the required sample rate and channel format.
3. Render partial and final transcription events in the consultation UI.
4. Show stable provider-independent errors to the user.
5. Measure transcription latency and record model version metadata.

## Phase 2.3 — Indigenous-language transcription

### Activities

1. Define supported language codes and model capability metadata.
2. Establish the evaluation dataset and consent rules for native-speaker recordings.
3. Integrate or adapt the Whisper/MMS model path for Quechua, Aymara and Guarani.
4. Calculate WER by language using a repeatable evaluation command.
5. Expose model readiness and unsupported-language states in the UI.

## Phase 2.4 — Translation to Spanish

### Activities

1. Add a translation provider interface and NLLB/provider adapter.
2. Implement `POST /translations` with source language, source text and model metadata.
3. Normalize translation errors and provider timeouts.
4. Display original text and Spanish translation side by side.
5. Measure and record the baseline chrF++ score.

## Verification

- Unauthenticated WebSocket and translation requests are rejected.
- Unsupported languages return a stable client error.
- Audio protocol errors do not create clinical records.
- Original text and translation are clearly distinguished in the UI.
- WER and chrF++ measurements are reproducible from documented datasets.
- Existing `/transcribe` behavior remains covered by regression tests.

## Sprint acceptance criteria

- The physician sees transcription while speaking.
- A supported indigenous-language recording produces source text.
- The physician can read the Spanish translation.
- AI failures are visible, actionable and do not silently persist data.
