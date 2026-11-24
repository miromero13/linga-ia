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

Run the backend with `.[asr]`, start the frontend, select a supported source language, press **Grabar en vivo**, and then **Detener y procesar**. The browser sends authenticated 16 kHz mono PCM chunks through the WebSocket. Meta MMS and local NLLB load lazily and remain cached in the backend process. The evaluation commands remain offline and are the reproducible WER/chrF++ gates.

Default ASR models are `pollitoconpapass/whisper-small-cuzco-quechua` for `quy` and `Omar-Condori/whisper-small-aymara` for `ayr`. The CLI accepts `--model-id-quy` and `--model-id-ayr`; the legacy `--model-id` option applies one model to every language. The live translation provider defaults to `facebook/nllb-200-distilled-600M` and can be changed with `TRANSLATION_MODEL_ID`; select its runtime with `TRANSLATION_DEVICE`. Override live ASR models with `WHISPER_MODEL_QUY` and `WHISPER_MODEL_AYR`; select the ASR runtime with `WHISPER_DEVICE`. Guaraní (`grn`) remains explicitly unavailable until a validated ASR model is configured.

## Translation chrF++ baseline

Prepare a separate local JSONL manifest from `translation-manifest.template.jsonl` with human-verified Spanish references and the system hypotheses. Do not commit recordings, personal data, consent evidence or generated reports.

Validate the manifest without scoring:

```bash
cd backend
.venv/bin/python -m app.ai.translation.evaluate \
  --manifest ../evaluation/translation-manifest.jsonl \
  --validate-only
```

Run the reproducible baseline and write the report explicitly:

```bash
.venv/bin/python -m app.ai.translation.evaluate \
  --manifest ../evaluation/translation-manifest.jsonl \
  --output ../evaluation/translation-report.json
```

The report contains overall and per-language chrF++ scores on a 0–100 scale. The repository defines the evaluator and template, but no real consented translation dataset is present locally yet; therefore an actual Sprint 2 baseline score remains pending dataset availability.

## Interpretation

Compare WER and CER by language, variant, and speaker. Compare chrF++ by source language. Keep each evaluation set fixed, inspect failed samples, and record model ID, provider, dependency versions, and manifest provenance. Chunked CPU inference has no real-time or partial-text latency guarantee. Accuracy, dialect fit, fairness, licensing, and operational behavior still require review before deployment.
