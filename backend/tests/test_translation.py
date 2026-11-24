import asyncio

import pytest

from app.ai.translation import NLLBTranslator, TranslationCoordinator, TranslationError


class FakeTensor:
    def to(self, device: str) -> "FakeTensor":
        return self


class FakeTokenizer:
    def __init__(self) -> None:
        self.src_lang: str | None = None
        self.calls: list[dict[str, object]] = []

    def __call__(self, text: str, **kwargs: object) -> dict[str, FakeTensor]:
        self.calls.append({"text": text, **kwargs})
        return {"input_ids": FakeTensor()}

    def convert_tokens_to_ids(self, token: str) -> int:
        return {"spa_Latn": 77}[token]

    def batch_decode(self, generated: object, **kwargs: object) -> list[str]:
        return [" hola desde nllb "]


class FakeModel:
    device = "cpu"

    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.eval_called = False

    def to(self, device: str) -> "FakeModel":
        self.device = device
        return self

    def eval(self) -> None:
        self.eval_called = True

    def generate(self, **kwargs: object) -> list[str]:
        self.calls.append(kwargs)
        return ["generated"]


def make_translator() -> tuple[NLLBTranslator, FakeTokenizer, FakeModel]:
    tokenizer = FakeTokenizer()
    model = FakeModel()
    translator = object.__new__(NLLBTranslator)
    translator.model_id = "facebook/nllb-200-distilled-600M"
    translator.device = "cpu"
    translator._tokenizer = tokenizer
    translator._model = model
    return translator, tokenizer, model


def test_nllb_translation_uses_indigenous_and_spanish_language_codes() -> None:
    translator, tokenizer, model = make_translator()

    result = translator.translate("rimaykullayki", "quy")

    assert result == "hola desde nllb"
    assert tokenizer.src_lang == "quy_Latn"
    assert tokenizer.calls[0]["text"] == "rimaykullayki"
    assert model.calls[0]["forced_bos_token_id"] == 77
    assert model.calls[0]["no_repeat_ngram_size"] == 3
    assert model.calls[0]["repetition_penalty"] == 1.05


def test_nllb_translation_rejects_unsupported_language() -> None:
    translator, _, _ = make_translator()

    with pytest.raises(TranslationError, match="Unsupported translation language"):
        translator.translate("texto", "grn")


def test_nllb_translation_dependencies_are_lazy_and_actionable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "transformers", None)

    with pytest.raises(TranslationError, match="Local NLLB translation dependencies are unavailable"):
        NLLBTranslator()


def test_translation_coordinator_uses_injected_local_provider() -> None:
    translator, _, _ = make_translator()

    result = asyncio.run(
        TranslationCoordinator(translator_factory=lambda: translator).translate(
            "rimaykullayki", "ayr"
        )
    )

    assert result == "hola desde nllb"
