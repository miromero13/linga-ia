"""Machine-translation adapters and coordination."""

from .service import GoogleTranslator, TranslationCoordinator, TranslationError

__all__ = ["GoogleTranslator", "TranslationCoordinator", "TranslationError"]
