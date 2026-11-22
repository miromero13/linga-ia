# SPRINT 3 — PATIENT TRANSLATION, GLOSSARY AND BILINGUAL RECORDS

## Deliverable

A complete bilingual consultation flow in which the physician validates the translation, the patient receives instructions in their language, the system can play the translation as audio, and the consultation stores the bilingual intervention and clinical evolution.

## Scope

- HU-10 — Deliver physician instructions in the patient's language.
- HU-11 — Apply a validated medical glossary.
- HU-12 — Play the translation as audio.
- HU-13 — Save the bilingual intervention.
- HU-14 — Register diagnoses, prescriptions and evolutions.

## Phase 3.1 — Clinical consultation foundation

### Activities

1. Create consultation, intervention, translation-version and validation tables.
2. Link consultations to patients, staff members and appointments.
3. Implement consultation lifecycle: draft, in progress, validated and closed.
4. Enforce `consultations:read` and `consultations:write` permissions.
5. Add optimistic locking/version checks for concurrent corrections.

### Existing files to use

- Patient and vital-sign modules from Sprint 1.
- AI adapters and authenticated transport from Sprint 2.
- `docs/ARCHITECTURE.md` data model and clinical workflow.

## Phase 3.2 — Validated glossary

### Activities

1. Create glossary term and language-pair models.
2. Import the initial medical vocabulary with provenance and validator fields.
3. Add native-speaker validation workflow.
4. Apply exact validated glossary terms before general translation fallback.
5. Version glossary changes and audit every validation.
6. Build physician glossary management and review screens.

## Phase 3.3 — Translation to the patient and TTS

### Activities

1. Implement Spanish-to-indigenous-language translation.
2. Add a patient-facing translation panel with clear source/target labels.
3. Add TTS adapter and language capability checks.
4. Connect translated text to audio playback.
5. Measure end-to-end latency and surface delays over three seconds.
6. Prevent automatic playback when the patient has not consented or the language is unsupported.

## Phase 3.4 — Bilingual clinical record

### Activities

1. Persist original text, machine translation, physician correction and final validated translation.
2. Store model, glossary and version metadata.
3. Add diagnosis, prescription and evolution forms.
4. Build the patient clinical-history view.
5. Make closed consultations immutable except through an audited correction workflow.
6. Add export-ready record serialization for certificates in Sprint 4.

## Verification

- A translation cannot be marked validated without the required physician permission.
- Glossary terms override the general translation result when validated.
- Every correction creates a new version and preserves the previous version.
- Audio playback handles unsupported language and provider errors.
- Closed consultations cannot be edited through normal endpoints.
- Patient history shows consultations, diagnoses and prescriptions through public API routes.

## Sprint acceptance criteria

- The patient receives written and audio instructions in their language when supported.
- Medical glossary terms use their validated translations.
- Original and final translated intervention text remain linked to the consultation.
- The clinical history shows diagnosis, prescription and evolution.
