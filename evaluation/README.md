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
     --model-id-quy pollitoconpapass/whisper-small-cuzco-quechua \
     --model-id-ayr Omar-Condori/whisper-small-aymara \
     --device cpu \
     --output ../evaluation/report.json
   ```

The model is downloaded only when the explicit evaluation or live smoke-test command is run. Reports are written only with an explicit `--output`; audio is never uploaded or persisted by the application. Only recordings with documented native-speaker consent and human-verified reference text may enter the evaluation manifest. Keep consent evidence outside the repository and use non-identifying speaker IDs.

## Live streaming mode

Run the backend with `.[asr]`, configure `GOOGLE_TRANSLATE_API_KEY`, start the frontend, select a supported source language, press **Grabar en vivo**, and then **Detener y procesar**. The browser sends authenticated 16 kHz mono PCM chunks through the WebSocket. Meta MMS loads lazily and remains cached in the backend process; Spanish translation uses Google Cloud Translation. The evaluation command remains offline and is the reproducible WER gate.

Default models are `pollitoconpapass/whisper-small-cuzco-quechua` for `quy` and `Omar-Condori/whisper-small-aymara` for `ayr`. The CLI accepts `--model-id-quy` and `--model-id-ayr`; the legacy `--model-id` option applies one model to every language. Override live runtime models with `WHISPER_MODEL_QUY` and `WHISPER_MODEL_AYR`; select the runtime with `WHISPER_DEVICE`. Guaraní (`grn`) remains explicitly unavailable until a validated ASR model is configured.

## Interpretation

Compare WER and CER by language, variant, and speaker. Keep the evaluation set fixed, inspect failed samples, and record model ID, device, dependency versions, and manifest provenance. Chunked CPU inference has no real-time or partial-text latency guarantee. Accuracy, dialect fit, fairness, licensing, and operational behavior still require review before deployment.
