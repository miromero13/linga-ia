# LingaIA

LingaIA captures complete browser microphone recordings and returns the original Quechua (`quy`) or Aymara (`ayr`) text together with a Spanish translation. The browser sends one 16 kHz mono PCM request after the user selects **Detener y traducir**; there is no real-time transcription path in the product UI.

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

The backend reads `GOOGLE_TRANSLATE_API_KEY` for Google Cloud Translation and `FRONTEND_ORIGIN` for the allowed browser origin. The first ASR request may load `facebook/mms-1b-all`; it remains cached in process memory and is reused for later recordings.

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

Open the Vite URL, choose Quechua or Aymara, allow microphone access, press **Grabar**, and then **Detener y transcribir**. Model loading and CPU inference may take several seconds.

## Backend contract

The local API uses stable routes without a URL version prefix.

`POST /transcribe?language_code=quy|ayr` accepts complete signed 16-bit little-endian mono PCM at 16 kHz and returns:

```json
{"source_text":"…","translation":"…"}
```

The endpoint uses Meta MMS for ASR and Google Cloud Translation v2 for translation. Audio is not persisted. Missing API configuration, quota or authorization failures, unavailable downloads, unsupported language codes, and inference failures return actionable HTTP errors.

## Evaluation and tests

Run each check from the repository root:

```bash
cd backend && .venv/bin/pytest -q
cd frontend && npm run build
cd frontend && npm run lint
```

The current frontend lint command reports warnings from generated shadcn components; these do not fail the command. No CI job is configured for this sprint; run the checks locally before continuing work.

The offline evaluation harness remains useful for ASR experiments, but model quality and translation quality require representative Quechua/Aymara recordings and must not be inferred from successful model loading alone. See [`evaluation/README.md`](evaluation/README.md).
