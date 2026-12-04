# Automatic text-to-text training and held-out evaluation

## Try it in the admin panel

1. Restart the backend after updating this code and open the existing frontend.
2. Sign in as `Administrator` and open **Administración → Traducción IA** (`/admin/translation-training`).
3. Upload `docs/plantilla-traduccion.xls`, or download/fill the Excel 2003 XML `.xls` template. Keep the XML format, not binary `.xls` or `.xlsx`.
4. Columns remain `id`, `source_language` (`quy`), `source_text`, `target_language` (`es`), `target_text`. No audio is needed; optional `audio_path` is ignored. Use at least three distinct phrase families; a single sentence cannot provide an honest independent test.
5. Click **Iniciar entrenamiento**. Preparation, training, checkpoint selection and evaluation happen automatically. The panel polls progress; do not start duplicate jobs.
6. In **Evaluación automática**, check cleaned/duplicate counts and the train/validation/test counts. With the current 200-row draft, the deterministic split is **162 training, 19 validation, 19 test across 140 lexical families**. Adding/changing data can change the split; every job saves its manifest.
7. Compare the **Prueba independiente** row: selected-model chrF++ versus NLLB base. This is not the old `200/200` memorization score.
8. If the job says **Modelo activado**, copy an input from **Frases de prueba que no se usaron para entrenar** into **Probador** and compare the output with the reference/generated result. The active model ID should match this job.
9. If it says **Modelo no activado**, the run finished but did not beat the base on held-out test or regressed on validation. The previous active model is intentionally retained. The report still shows the candidate's results; the Probador continues using the previous model.

No automatic process certifies the Quechua reference translations. The 200 supplied pairs are a draft and may contain linguistic errors. More epochs or better automatic metrics cannot turn incorrect labels into correct medical translations.

## Automatic preparation

- Trim and validate fields, identify exact normalized source/target pairs, remove harmless duplicates and reject the same normalized source with contradictory targets. Reused IDs on different pairs are rejected. The rejection occurs before creating a job or writing training inputs.
- Group lexical near-duplicates using connected components: equal normalized source/reference, or character-sequence similarity at least 0.80 on either side (minimum 12 characters for approximate matching). Case, punctuation/spacing and typographic apostrophe differences are normalized for grouping. Similar but semantically different phrases are grouped, not called contradictions.
- Keep each whole family in exactly one partition. A deterministic SHA-256 family ordering allocates approximately 80/10/10 of families, not necessarily rows; all three partitions must be nonempty. It is independent of spreadsheet row order.
- This is a conservative lexical rule, not a promise to recognize all semantic paraphrases. Very small test sets give uncertain results. Preserve a fixed external benchmark for later quality decisions; repeatedly tailoring data after inspecting test results can overfit the benchmark.
- `dataset.json` stores the private prepared rows, family IDs and split manifest. No synthetic translations or external dataset is added. A new run starts from the configured base and only its newly submitted rows; previous data/checkpoints are not deleted or accumulated.

## Training, selection and activation

- Real AdamW optimization updates the final two encoder and decoder blocks plus stack layer normalization. Embeddings/earlier blocks stay frozen. Learning rate `2e-4`, seed 42, batch one, maximum 512 training tokens; oversized training examples are rejected instead of silently truncated.
- Only **train** rows are encoded as optimizer labels. Validation/test references never enter backward passes.
- Evaluate validation after epoch 1, every five epochs and the final epoch. Select the highest mean validation chrF++, using validation exact-match only as a tie-breaker. Stop after three evaluations without improvement or the epoch limit (`TRANSLATION_TRAINING_EPOCHS`, default 30, range 1–100).
- Restore the validation winner (not the last epoch), save/reload and reproduce its validation score. Then evaluate the locked candidate on **test**. Load a fresh base model and evaluate exactly the same test rows. Test results never choose the checkpoint or the stopping epoch.
- Activate only when test chrF++ strictly improves the base and validation chrF++ does not regress. An otherwise successful run can complete without activation. No fixed score here certifies clinical readiness; automatic overlap metrics can miss meaningful errors and negations.
- The standard inference endpoint uses neural checkpoint weights, never an Excel answer lookup. Quechua dynamically follows the active pointer; Aymara stays on the configured base.
- New jobs use the version-2 held-out protocol. Older checkpoints/jobs remain readable and active until an eligible replacement exists; old in-sample `quality` reports are explicitly labelled as memorization rather than independent evaluation.

## Runtime and API

Requires existing backend `asr` ML dependencies (`torch`, `transformers`) and compatible NLLB tokenizer/model access. No extra package or external service was added. CPU inference/training and preparation of very large spreadsheets may be slow; full NLLB needs sufficient memory and several GB of disk space.

- `POST /translations/training`: administrator-only JSON `{ "rows": [...] }`, 1–5,000 raw rows, text only. Returns HTTP 202 on admission; 422 for contradictions/invalid data/too few distinct families, 409 if another job is running, 503 for unavailable worker/storage.
- `GET /translations/training`: admin-only `{ "job": null | {...}, "active_model": null | {...} }`. Job adds `evaluation`, `activated` and `activation_reason`; legacy `quality` remains optional.
- `evaluation` includes preparation counts, split IDs, selected epoch, phase, baseline/candidate validation and test chrF++/exact-match metrics, and up to five lower-scoring test examples.
- `POST /translations`: unchanged inference contract, still requires `translations:use`.

Training runs in a POSIX subprocess, serialized by inherited `flock` across API workers. Interrupted processes are marked failed by status inspection. Failed/unimproved jobs never replace the active pointer. Private ignored artifacts are in `backend/data/translation-training`, or an absolute `TRANSLATION_TRAINING_ROOT` inside `backend/`. Do not upload patient identifiers or secrets. No artifact deletion is performed automatically.

## Developer checks

```bash
cd backend
.venv/bin/pytest -q
cd ../frontend
npm test
npm run build
npm run lint
```

Offline tiny-model tests exercise real optimization and two subprocess jobs without network or external weights. They assert optimizer labels belong only to the train partition, independent fresh-base initialization, saved/reloaded validation selection, final test reports and activation/retention rules. These mechanics do not prove medical translation quality or that all unseen phrases will improve.
