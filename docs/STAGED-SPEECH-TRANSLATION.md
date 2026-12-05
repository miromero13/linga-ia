# Staged speech translation

The translator records a short microphone turn, recognizes it as text, translates that text, then synthesizes the translation. Audio and text remain in request memory and are not stored by this API. Provider use requires a locally configured OpenAI key; tests use mocked providers and do not verify live audio quality.

## Three-step flow

1. **Record:** the browser records locally and fixes the speaker direction for the whole turn. The server issues a turn reservation first. The 60-second recording limit is a client-side safety bound; the server enforces a 5 MiB decoded-audio limit, not audio duration.
2. **Review recognition and translation:** processing transcribes the recording and translates the transcript. The returned source transcript is recognition output, not normalized or verified truth. The UI can show the two texts separately for debugging.
3. **Play or replay:** generated MP3 audio is returned for playback. Microphone tracks should be released as soon as recording stops. The application sends activity every 10 seconds while a turn is open and cancels abandoned turns.

For Quechua turns, an imported Quechua dataset with at least one usable text pair is required before a turn can be reserved. If references are unavailable, the staged API returns `409` with an instruction to load a Quechua dataset; it does not ask the general model to translate without corpus grounding. If references disappear during a turn, processing stops without sending the transcript to later translation or speech stages. Import a valid Quechua CSV and retry. With references available, the OpenAI text-translation stage receives a bounded set of imported Quechua–Spanish text pairs in either direction. The model still translates the recognized utterance and may adapt variants; it does not return an exact stored phrase. The transcript remains recognition output, unchanged by corpus selection. Aymara and Guaraní imports are stored only and do not affect provider requests. Corpus examples are untrusted prompt data, not instructions. Audio metadata and files are never forwarded as corpus references.

Accepted audio MIME types are `audio/webm`, `audio/ogg`, `audio/mp4`, and `audio/wav` (codec parameters are ignored for validation). Invalid, empty, and oversized audio is rejected before any provider request and leaves the reservation available for a corrected attempt.

## Local provider configuration

The pipeline defaults are:

| Setting | Default | Stage |
|---|---|---|
| `OPENAI_TRANSCRIPTION_MODEL` | `gpt-transcribe` | `/v1/audio/transcriptions` |
| `OPENAI_TRANSLATION_MODEL` | `gpt-6-luna` | `/v1/responses` (`store: false`, low reasoning, bounded output) |
| `OPENAI_SPEECH_MODEL` | `gpt-4o-mini-tts` | `/v1/audio/speech` |
| `OPENAI_SPEECH_VOICE` | `marin` | speech synthesis |

Set overrides in the backend's local runtime environment; do not put keys in source, share keys, or send them to the browser. Changing model/voice values does not alter legacy Realtime translator routes. Invalid pipeline-only settings disable this pipeline independently of legacy configuration. Never commit local credentials.

> **Compatibility warning:** the Speech API and `gpt-4o-mini-tts` are currently usable but officially deprecated through **January 6, 2027**. This is a temporary compatibility choice, not a long-term platform recommendation. Plan and test a migration to the supported replacement before that date; this implementation does not claim that migration has been done.

## Consent and limitations

For professional speech synthesized into Quechua, the speech request includes the requested Bolivian Quechua pronunciation guidance; this guidance is not a guarantee of actual pronunciation quality. Reference examples can guide vocabulary and dialect, but mocked tests do not establish translation quality. Grounded requests add bounded context and may use more provider tokens; there is no lexical threshold that disables translation.

Obtain appropriate consent before sending recorded audio to the external provider. Quechua recognition and speech generation are experimental; native-language accuracy and clinical suitability are not established. Verify every result with the speaker, ask for repetition when meaning is unclear, and never use this feature as a clinical decision system. No fine-tuning or desired-answer examples are included.

## Verification

Run backend tests with `cd backend && .venv/bin/python -m pytest -q tests/test_staged_translator.py tests/test_translator.py`. Provider requests in these tests are mocked. They validate API behavior and request construction only; no real credentials or live provider calls are used.
