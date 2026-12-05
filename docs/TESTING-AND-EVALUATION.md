# Pruebas y Evaluación de Modelos de IA

Este documento describe los tres niveles de verificación implementados en LingaIA y cómo ejecutar cada uno para obtener evidencia reproducible.

---

## 1. Pruebas Unitarias e Integración de Backend (Pytest) y Componentes (Vitest)

Validan de forma aislada la lógica de negocio, validaciones clínicas, control de acceso (RBAC), importación de datasets CSV, grounding léxico de Quechua y el cálculo matemático de métricas (`WER` y `chrF++`), utilizando SQLite en memoria y mocks de OpenAI.

- **Herramientas**:
  - Backend: **Pytest** (`backend/tests/`).
  - Frontend (componentes): **Vitest + React Testing Library** (`frontend/src/**/*.test.ts(x)`).

### Cómo ejecutar

Desde `backend/`:

```bash
cd backend
```

- **Módulos clínicos y autenticación** (pacientes, citas, consultas, auth):
  ```bash
  .venv/bin/python -m pytest tests/test_patients.py tests/test_appointments.py tests/test_consultations.py tests/test_auth.py -v
  ```
- **Datasets, grounding de Quechua y métricas WER/chrF++**:
  ```bash
  .venv/bin/python -m pytest tests/test_datasets.py tests/test_corpus_grounding.py tests/test_eval_metrics.py -v
  ```
- **Suite completa del backend** (excluyendo el test conocido pendiente de revocación de rol en caliente):
  ```bash
  .venv/bin/python -m pytest -v -k "not test_role_revoked_in_database_during_provider_call_discards_result"
  ```

Desde la raíz del proyecto para pruebas unitarias de frontend:

```bash
npm --prefix frontend test
```

---

## 2. Pruebas Funcionales Automatizadas E2E (Playwright)

Verifican flujos críticos de extremo a extremo en **Google Chrome real** contra la aplicación Vite, con interceptación determinística de la API (`http://127.0.0.1:8000`).

- **Herramienta**: **Playwright** (`frontend/playwright.config.ts`, `frontend/e2e/critical-flows.spec.ts`).
- **Casos cubiertos**:
  1. Redirección a `/login` sin sesión e inicio de sesión exitoso.
  2. **TC-E04**: validación de datos incompletos al registrar un paciente (alerta por fecha de nacimiento faltante) y registro válido.
  3. Importación de un dataset CSV de Quechua desde `/datasets` (vista previa de frases/referencias de audio y alta en la tabla).
  4. Control de acceso por rol (RBAC): bloqueo de `/datasets` para usuarios sin rol `Administrator`.
  5. Traductor independiente (`/translator`): creación de contexto y cambio de idioma (`qu` → `ay`).

### Cómo ejecutar

Desde la raíz del proyecto:

- **Ejecución en terminal**:
  ```bash
  npm --prefix frontend run test:e2e
  ```
- **Abrir el reporte HTML visual** (ideal para capturas de evidencia):
  ```bash
  npx --prefix frontend playwright show-report playwright-report
  ```
- **Modo interactivo (UI de Playwright)** para observar la ejecución paso a paso:
  ```bash
  cd frontend && npx playwright test --ui
  ```

---

## 3. Evaluación de Modelos de Inteligencia Artificial (WER y chrF++)

Evalúa la calidad de transcripción y traducción del pipeline por etapas de **OpenAI** (`gpt-transcribe` para STT y `gpt-6-luna` para traducción con `store: false`), aplicando el mismo grounding léxico bidireccional del traductor (`backend/app/modules/translator/corpus.py`) con esquema **leave-one-out** o contra un CSV de referencias separado.

- **Métricas** (`backend/app/modules/translator/eval_metrics.py`):
  - **WER (Word Error Rate)**: distancia de edición por palabra (preservando apóstrofos del quechua como `k'iriykita`). Menor es mejor (`0.0` = coincidencia exacta).
  - **chrF++** (Popović 2017): F-score (`beta = 2.0`, escala `0–100`) combinando n-gramas de caracteres `1..6` y n-gramas de palabras `1..2`, adecuado para lenguas aglutinantes como quechua, aymara y guaraní. Mayor es mejor.
- **Script CLI**: `backend/scripts/evaluate_openai_translation.py` (lee automáticamente `OPENAI_API_KEY` desde `backend/.env`).

### Cómo ejecutar

Desde `backend/`:

```bash
cd backend
```

- **Validación sin llamadas a OpenAI (`--dry-run`)**:
  ```bash
  .venv/bin/python -m scripts.evaluate_openai_translation \
    --csv ../docs/data/plantilla-dataset.csv \
    --mode translation \
    --direction es-origin \
    --dry-run
  ```
- **Evaluación real de traducción Español → Quechua con `chrF++`** (muestra de 5 frases; omitir `--limit 5` para evaluar todo el CSV):
  ```bash
  .venv/bin/python -m scripts.evaluate_openai_translation \
    --csv ../docs/data/plantilla-dataset.csv \
    --mode translation \
    --direction es-origin \
    --limit 5 \
    --output-json eval_report.json
  ```
- **Evaluación completa con audios locales (`WER` + `chrF++`)** cuando el CSV incluye rutas válidas en `audio_path`:
  ```bash
  .venv/bin/python -m scripts.evaluate_openai_translation \
    --csv ./benchmark_con_audios.csv \
    --mode full \
    --direction origin-es \
    --output-json eval_full.json
  ```

El reporte JSON generado (`eval_report.json` / `eval_full.json`) guarda tanto el resumen de métricas del corpus (`wer`, `chrf_pp`, `chrf_precision`, `chrf_recall`) como las predicciones y puntajes individuales frase por frase.
