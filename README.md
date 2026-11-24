# LingaIA

LingaIA captures browser microphone audio and streams 16 kHz mono PCM through an authenticated WebSocket. It returns Quechua (`quy`) or Aymara (`ayr`) source text together with an approximate Spanish translation generated locally by NLLB; no external translation API key is required.

## Quick start (local development)

Sprint 0 is intentionally local-only. Docker, cloud deployment and GitHub Actions CI are deferred until the final deployment sprint.

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev,asr]'
cp .env.example .env  # optional; fill in provider credentials as needed
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The backend reads `FRONTEND_ORIGIN`, `TRANSLATION_MODEL_ID` and `TRANSLATION_DEVICE`. The first ASR or translation request may download and load local models; they remain cached in process memory and are reused for later requests.

Check the local health route:

```bash
curl http://127.0.0.1:8000/health
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend uses Vite, React, TypeScript, Tailwind CSS, shadcn/ui and Zustand. The complete shadcn catalog is available under `frontend/src/components/ui/`; application features should import shared components from there instead of creating duplicate primitives.

Open the Vite URL, sign in with a user that has `translations:use`, choose Quechua or Aymara, allow microphone access, press **Grabar en vivo**, and then **Detener y procesar**. Model loading and CPU inference may take several seconds.

## Backend contract

The local API uses stable routes without a URL version prefix.

`POST /transcribe?language_code=quy|ayr` accepts complete signed 16-bit little-endian mono PCM at 16 kHz and returns source text plus a local NLLB translation. `POST /translations` accepts source text and model metadata for an explicit translation request. Audio and clinical records are not persisted by these endpoints. Missing model dependencies, unavailable downloads, unsupported language codes and inference failures return actionable HTTP errors.

## Evaluation and tests

Run each check from the repository root:

```bash
cd backend && .venv/bin/pytest -q
cd frontend && npm run build
cd frontend && npm run lint
```

The current frontend lint command reports warnings from generated shadcn components; these do not fail the command. No CI job is configured for this sprint; run the checks locally before continuing work.

The offline evaluation harness remains useful for ASR experiments, but model quality and translation quality require representative Quechua/Aymara recordings and must not be inferred from successful model loading alone. See [`evaluation/README.md`](evaluation/README.md).
