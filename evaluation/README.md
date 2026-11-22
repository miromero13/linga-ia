# Offline ASR evaluation

This harness measures source transcription quality for Quechua and Aymara. It is a quality gate, not proof of production readiness: language coverage advertised by a checkpoint does not establish accuracy for a particular variant, speaker population, microphone, or acoustic environment.

## Quick path

1. Collect consented recordings and human-verified reference transcripts.
2. Prepare local **16 kHz mono** audio.
3. Copy `manifest.template.jsonl` to a local manifest and replace placeholders.
4. Install the optional ASR dependencies:

   ```bash
   cd backend
   .venv/bin/python -m pip install -e '.[asr]'
   ```

5. Validate without loading a model:

   ```bash
   .venv/bin/python -m app.asr.evaluate --manifest ../evaluation/manifest.jsonl --validate-only
   ```

6. Run a local ASR evaluation:

   ```bash
   .venv/bin/python -m app.asr.evaluate \
     --manifest ../evaluation/manifest.jsonl \
     --model-id pollitoconpapass/whisper-small-cuzco-quechua \
     --device cpu \
     --output ../evaluation/report.json
   ```

The model is downloaded only when the explicit evaluation or live smoke-test command is run. Reports are written only with an explicit `--output`; audio is never uploaded or persisted by the application.

## Live chunked mode

Run the backend with `.[asr]`, configure `GOOGLE_TRANSLATE_API_KEY`, start the frontend, select a source language, press **Grabar**, and then **Detener y traducir**. The browser sends one complete 16 kHz mono PCM request. Meta MMS loads lazily and remains cached in the backend process; Spanish translation uses Google Cloud Translation. Inference may take several seconds, especially on CPU; this UI does not use real-time transcription.

Default models are `pollitoconpapass/whisper-small-cuzco-quechua` for `quy` and `Omar-Condori/whisper-small-aymara` for `ayr`. Override them with `WHISPER_MODEL_QUY` and `WHISPER_MODEL_AYR`; select the runtime with `WHISPER_DEVICE`.

## Interpretation

Compare WER and CER by language, variant, and speaker. Keep the evaluation set fixed, inspect failed samples, and record model ID, device, dependency versions, and manifest provenance. Chunked CPU inference has no real-time or partial-text latency guarantee. Accuracy, dialect fit, fairness, licensing, and operational behavior still require review before deployment.
