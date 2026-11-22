"""Isolated local Quechua test: text translation and optional audio transcription."""

from __future__ import annotations

import argparse
from pathlib import Path


TRANSLATION_MODEL = "facebook/nllb-200-distilled-600M"
ASR_MODEL = "openai/whisper-small"
SOURCE_LANGUAGE = "quy_Latn"
TARGET_LANGUAGE = "spa_Latn"


def language_id(tokenizer, language_code: str) -> int:
    """Resolve an NLLB language ID across Transformers versions."""
    language_map = getattr(tokenizer, "lang_code_to_id", None)
    if isinstance(language_map, dict) and language_code in language_map:
        return int(language_map[language_code])

    get_lang_id = getattr(tokenizer, "get_lang_id", None)
    if callable(get_lang_id):
        return int(get_lang_id(language_code))

    token_id = tokenizer.convert_tokens_to_ids(language_code)
    if not isinstance(token_id, int) or token_id < 0:
        raise RuntimeError(f"Could not resolve NLLB language code: {language_code}")
    return token_id


def translate_text(text: str, tokenizer, model, torch) -> str:
    tokenizer.src_lang = SOURCE_LANGUAGE
    inputs = tokenizer(text, return_tensors="pt")
    inputs = {name: value.to(model.device) for name, value in inputs.items()}
    generated = model.generate(
        **inputs,
        forced_bos_token_id=language_id(tokenizer, TARGET_LANGUAGE),
        max_new_tokens=200,
        no_repeat_ngram_size=3,
    )
    return tokenizer.batch_decode(generated, skip_special_tokens=True)[0].strip()


def transcribe_audio(audio_path: Path, torch) -> str:
    from transformers import pipeline

    device = 0 if torch.cuda.is_available() else -1
    asr = pipeline(
        "automatic-speech-recognition",
        model=ASR_MODEL,
        device=device,
    )
    result = asr(
        str(audio_path),
        generate_kwargs={"language": "qu", "task": "transcribe"},
    )
    return str(result["text"]).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", help="Quechua text to translate")
    parser.add_argument("--audio", type=Path, help="Audio file to transcribe and translate")
    parser.add_argument(
        "--translation-model",
        default=TRANSLATION_MODEL,
        help="Hugging Face translation model ID",
    )
    args = parser.parse_args()

    if args.text and args.audio:
        parser.error("use --text or --audio, not both")
    if args.audio and not args.audio.is_file():
        parser.error(f"audio file not found: {args.audio}")

    try:
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    except ImportError as exc:
        print("Faltan dependencias. Instalá: torch transformers accelerate")
        print(f"Detalle: {exc}")
        return 1

    print(f"Cargando modelo de traducción: {args.translation_model}")
    tokenizer = AutoTokenizer.from_pretrained(args.translation_model)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.translation_model)
    model.to("cuda" if torch.cuda.is_available() else "cpu")
    model.eval()

    if args.audio:
        print(f"Cargando modelo de audio: {ASR_MODEL}")
        source_text = transcribe_audio(args.audio, torch)
        print(f"Transcripción Quechua: {source_text}")
    else:
        source_text = args.text or input("Texto en Quechua: ").strip()

    if not source_text:
        print("Error: el texto no puede estar vacío.")
        return 1

    translation = translate_text(source_text, tokenizer, model, torch)
    print(f"Traducción al español: {translation}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
