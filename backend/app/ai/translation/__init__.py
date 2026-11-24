"""Machine-translation adapters and coordination."""

from .service import (
    LocalNLLBTranslator,
    NLLBTranslator,
    TranslationCoordinator,
    TranslationError,
)

__all__ = [
    "LocalNLLBTranslator",
    "NLLBTranslator",
    "TranslationCoordinator",
    "TranslationError",
]
