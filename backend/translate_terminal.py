"""Translate one Quechua or Aymara sentence from the terminal."""

from __future__ import annotations

from app.ai.translation import GoogleTranslator, TranslationError


def main() -> int:
    print("LingaIA - Google Translation test")
    language_code = input("Idioma (quy=Quechua, ayr=Aymara): ").strip().lower()
    text = input("Texto a traducir: ").strip()

    if language_code not in {"quy", "ayr"}:
        print("Error: el idioma debe ser 'quy' o 'ayr'.")
        return 1
    if not text:
        print("Error: el texto no puede estar vacío.")
        return 1

    try:
        translation = GoogleTranslator().translate(text, language_code)
    except TranslationError as exc:
        print(f"Error de traducción: {exc}")
        return 1

    print(f"Español: {translation}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
