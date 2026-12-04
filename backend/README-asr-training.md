# Administrator Whisper training

A separate admin page, `/admin/asr-training`, accepts an Excel transcription manifest plus an actual WAV ZIP, runs genuine short-recording Whisper fine-tuning, reports validation/test WER and CER, and provides a raw WAV transcription tester. Text translation training is unchanged. Spanish end-user steps: [`../docs/ASR-TRAINING.md`](../docs/ASR-TRAINING.md).

## API

All routes require an authenticated user with the exact `Administrator` role, checked before parsing uploads. No multipart dependency or new package is required.

| Route | Input and result |
|---|---|
| `POST /asr-training/datasets` | JSON rows with `id`, relative `audio_path`, `texto_quechua`, optional `speaker_id`; creates private pending dataset |
| `PUT /asr-training/datasets/{id}/audio` | Raw `application/zip`; validates all referenced WAVs and publishes immutable ready metadata |
| `POST /asr-training/jobs` | JSON `{ "dataset_id": "..." }`; starts one actual subprocess with inherited POSIX lock, returns 202 |
| `GET /asr-training` | Latest job, WER/CER report, activation decision and active model |
| `POST /asr-training/test` | Raw `audio/wav`; returns actual `{ "text", "model_id", "trained" }`, without persisting the test audio |

Manifest JSON is limited to 4 MiB, 1–1,000 rows, nonblank normalized transcripts up to 2,000 characters, unique IDs and audio paths. Empty/missing speaker uses `speaker_01`. Clients cannot choose model IDs or server paths.

## Upload and storage guards

- ZIP: 64 MiB compressed, 128 MiB expanded, at most 1,000 members. Referenced WAVs are at most 1 MiB each, uncompressed PCM16 mono 16 kHz, 0.25–30 seconds, non-silent and complete.
- Reject absolute/traversal/backslash/drive paths, duplicate/case-colliding paths, symlinks, encrypted/unsupported archives, missing or unreferenced WAVs, invalid/truncated audio and identical PCM recordings under different names. No `extractall` or shell execution.
- Validate before staging/writing. A per-dataset `flock` plus readiness recheck prevents concurrent uploads from replacing validated audio. Ready datasets are immutable. Invalid input cannot mutate the existing manifest/audio.
- Private `0700` directories / `0600` files under ignored `backend/data/asr-training`. `ASR_TRAINING_ROOT` must be an absolute path inside `backend/`. Models and accepted datasets are never automatically deleted; only task-created temporary staging is cleaned on a failed upload.
- Corpus metrics are stored privately; do not upload patient identifiers or voice recordings without permission.

## Actual training and inference

`ASR_TRAINING_MODEL_ID` defaults to the project's existing Quechua Whisper checkpoint `pollitoconpapass/whisper-small-cuzco-quechua`; this is a starting checkpoint, not a claim of Bolivian linguistic validation. `ASR_TRAINING_DEVICE=cpu` and `ASR_TRAINING_EPOCHS=5` by default (epochs range1–30). First use may download/cache that model. Requires the existing optional backend ASR extra (`torch`, `transformers`, NumPy), sufficient RAM and local disk. CPU training may be slow.

Each run loads that base fresh, never the prior active checkpoint. Real AdamW optimization updates the final two encoder/decoder blocks and stack layer normalization, leaving embeddings/earlier blocks frozen. Learning rate `1e-4`; Torch and NumPy seed42 (Whisper SpecAugment uses NumPy). Only train recordings enter backward passes. Transcriptions longer than the model decoder context are rejected.

Unique PCM hashes deterministically assign approximately80/10/10 of recordings, with all three partitions nonempty. This is explicitly a **known-speaker, recording-disjoint demo**, not a claim about new speakers. Same transcript across different takes is allowed; repeated copies of the same audio are not.

Validation WER (CER tie-breaker) chooses the best epoch; training stops after three stale validation evaluations or the configured maximum. Restore the winner, save/reload and reproduce validation, then evaluate test against a freshly loaded base. Only lower test WER/CER without validation regression activates the checkpoint. Otherwise the run completes with `activated=false` and preserves the previous model. Failures likewise retain the active pointer. WER/CER may exceed100% and are error rates, not confidence values.

The shared runtime uses the checkpoint tokenizer's explicit decoder prefix and generic encoder-decoder generation for <=30-second audio. It never passes unsupported `language='quy'` to Whisper and does not invoke Whisper translation or long-form timestamp heuristics. Training evaluation, the WAV tester and active live ASR use the same runtime.

The existing `LiveASRCoordinator` uses the active trained Whisper only for Quechua. Model refresh is serialized and deferred while captures are active; in-flight captures retain their original model. Without an active checkpoint it retains MMS, and Aymara continues through MMS. Injected adapter test seams are preserved.

## Checks and limitations

```bash
cd backend
.venv/bin/python -m pytest -q
cd ../frontend
npm test
npm run build
npm run lint
```

Tests construct a real tiny Whisper model/processor locally, optimize on synthetic waveforms, assert changed weights and fresh-base determinism, run a real worker subprocess through upload/start/status/test APIs, verify upload/activation guards and pin live-capture/Aymara behavior. No network or external model download is required for these tests. Synthetic waveforms prove mechanics only: no user recordings were supplied, so speech recognition quality and full-size training performance are not established.
