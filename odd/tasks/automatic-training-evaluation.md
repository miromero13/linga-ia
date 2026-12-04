# Automatic text training evaluation
Automate the existing Excel pipeline without generating new translations; measure held-out performance instead of memorization.
Branch: feat/text-translation-training. Checks: pytest, real tiny-model pipeline, frontend tests/build/lint. Prior commit-selector cancellation stays binding; no commits/publication. One parent correction round remains; no budget reset.

## Specs
S1. Accepted proposal: "Limpiar duplicados y detectar pares contradictorios."
S2. Accepted proposal: "Separar entrenamiento, validación y prueba, evitando frases casi idénticas entre conjuntos."
S3. Accepted proposal: "Entrenar y elegir el checkpoint por su resultado en frases que no vio."
S4. Accepted proposal: "Compararlo con NLLB base y mostrar qué mejoró y qué sigue fallando."
S5. Accepted proposal: "usando primero el Excel actual, sin inventar más traducciones"
S6. Authorization: "Hacelo y dime como probar"

S7. "Hace commits convencionales en ingles por implementacion de todo lo que hay por favor, de todo"

## Tasks
T1 | S1-S2,S5 | parent | done | Cleanup/split tests passed; actual200 rows form140 families,162 train/19 validation/19 test; preflight rejects invalid before writes | commit: 9782c134123bae9268747435db023f916beaaa7a
T2 | S3-S5 | parent | done | Validation-winner restoration and post-reload held-out/base comparison implemented; real optimizer-label and subprocess smoke plus winner-weight restoration tests passed | commit: 2513c3e3838c870bb488b6e909d0e902428bc0c9
T3 | S4,S6 | parent | done | Admin report and test examples implemented;35 frontend tests/build/lint passed; detailed steps in backend/README-training.md and main plan | commit: c03a5ede0db08900ac30b22b8d50ecb68c5088ce
T4 | S1-S6 | parent + independent verifier | done | 109 backend +35 frontend tests, build/lint/diff-check passed; independent static verifier found no actionable bugs (did not rerun commands) | commit: 2513c3e3838c870bb488b6e909d0e902428bc0c9, c03a5ede0db08900ac30b22b8d50ecb68c5088ce

T5 | S7 | parent | done | Explicitly authorized local Conventional Commits in English, grouped by implementation; no publication | commit: final documentation commit (this file)

## Log
L1. Original authorization verbatim: "Hacelo y dime como probar". Accepted proposal verbatim: "Sí. **Puedo automatizar la preparación, el entrenamiento y la evaluación**, sin que tengas que hacerlo a mano:\n\n- Limpiar duplicados y detectar pares contradictorios.\n- Separar entrenamiento, validación y prueba, evitando frases casi idénticas entre conjuntos.\n- Entrenar y elegir el checkpoint por su resultado en frases que no vio.\n- Compararlo con NLLB base y mostrar qué mejoró y qué sigue fallando.\n\nLo que **no puedo garantizar automáticamente** es que las traducciones quechuas sean correctas. Generar miles de frases con IA sin revisarlas podría empeorarlo.\n\n¿Querés que implemente ese flujo automático usando primero el Excel actual, sin inventar más traducciones?"
L2. Current 200/200 metric is in-sample fit; it cannot select generalizing models. Preserve old models/jobs and auth/worker locking. No phrase retrieval; no audio needed. Technical defaults: deterministic lexical similarity families on source OR reference, whole-family ~80/10/10 split (minimum3 families); this avoids lexical near duplicates, not a claim of semantic/dialect validation. Exact normalized source with conflicting target is rejected, but similar sentences with different meanings are grouped, not falsely labelled contradictory. Validation chrF++ selects best epoch; held-out test is evaluated only after selection. New model activates only if held-out chrF++ improves base and validation does not regress; otherwise run completes with explicit not-activated reason and old active model retained. This supersedes prior all-training-pairs exact-fit activation for new jobs; legacy reports remain readable.
L3. RED: missing preparation/evaluation modules; UI rejected harmless repeated ID before server cleanup. GREEN:3 prep tests passed; existing200-row draft prepares as162/19/19 across140 families. Added generated chrF++ evaluation, validation-only selector, deterministic manifests, train-only optimizer labels, frozen embeddings, best trainable-weight restoration, and untouched final test vs freshly loaded base. Version2 report replaces in-sample proof for new jobs. No-improvement runs complete with activated=false and preserve old pointer; malformed/leaky reports fail closed.
L4. Initial full job-9 exit0:107 backend tests,35 frontend tests, build/lint/diff-check passed (existing dependency/lint/chunk warnings). Real tiny-model smoke now has3 distinct families; actual optimizer labels asserted train-only; two real subprocess jobs report held-out comparison and conditional activation. No full600M200-row retraining was run or claimed. Added further public report/auth and actual real-weight restoration tests before final verification. Remaining inherited parent correction allowance still1; no reset.
L5. Final job-10 exit0:109 backend tests,35 frontend tests, build/lint/diff-check passed. Added public admin report test proves duplicate counts, activation and non-admin no-mutation rejection. Real tiny model test confirms optimizer sees only train labels; scripted validation decline at epoch5 restores exact epoch1 weights; final test is called only after restoration, on same test IDs for candidate/base. Two actual subprocess runs exercise the protocol. Independent verifier mx0lmxeu-b-5fpq returned S1-S6 met by inspection/no actionable defects, no commands executed due its scratch payload limitation; parent runtime proof is explicit, not attributed to verifier. Optional suggested cases already covered in part or are non-blocking. Existing warnings only.
L6. Current production checkpoint/input untouched; no automatic full600M retraining claimed. User steps in backend/README-training.md: restart backend, upload existing docs/plantilla-traduccion.xls, start, inspect162/19/19 and base/candidate metrics, then use displayed test examples in Probador only when job activated. If not improved, old model remains active. No invented translations, package install, commits or publication. Risk: items3 (training/status consumers) and4 (checkpoint activation/worker).

L7. New human authorization verbatim: "Hace commits convencionales en ingles por implementacion de todo lo que hay por favor, de todo". This supersedes the previous cancelled commit-organization decision for local Conventional Commits in English. Preserve all reviewed changes and include all versionable work; do not include ignored model/audio/runtime files. No push, PR or merge authorized. Source behavior/correction budgets remain unchanged; commit organization does not reset the exhausted correction budget.

L8. Local implementation commit ledger (all source paths staged explicitly; shared navigation/router split through the index without changing working files):
- `9782c134123bae9268747435db023f916beaaa7a` — feat(translation): prepare leakage-safe training datasets
- `2513c3e3838c870bb488b6e909d0e902428bc0c9` — feat(translation): train and evaluate local neural models
- `c03a5ede0db08900ac30b22b8d50ecb68c5088ce` — feat(admin): add text translation training workspace
- `76894a930e9e7ebeca06e49e9d14fd003e1177c8` — feat(asr): validate and partition private audio datasets
- `dd28dcbfeff6ad4e56188ba853ff39a260cd5d27` — feat(asr): train Whisper and activate evaluated checkpoints
- `4f5c775624dc38a9abacf6cc8627b7bec6a4ed57` — feat(admin): add voice recognition training workspace
- `d5ffeb28f3507531dbfb37dc9a7ee0e8c7c9c50c` — docs(training): add draft hospital datasets and implementation plan

Verification before commits: job-13 exit0, backend127 tests/frontend42 tests/build/lint/diff-check passed; existing warnings only. Full final workspace was verified; intermediate commit snapshots were not separately executed. Backend commits keep worker/API/model contracts and tests together even where above the advisory400-line size. Generated workbook XML accounts for much of the dataset-doc commit. No source correction, dependency installation, model/data deletion or publication performed. An optional sensitive-path metadata query was blocked; it was not retried and no private runtime paths were staged. Previous correction budgets remain exhausted; commit authorization does not reset them.
