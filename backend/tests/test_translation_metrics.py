import pytest

from app.ai.translation.metrics import compute_chrf_plus_plus


def test_identical_translation_has_perfect_chrf_plus_plus() -> None:
    assert compute_chrf_plus_plus("Hola mundo", "Hola mundo") == pytest.approx(100.0)


def test_translation_metric_is_case_and_punctuation_tolerant() -> None:
    assert compute_chrf_plus_plus("¡Hola, mundo!", "hola mundo") == pytest.approx(100.0)


def test_translation_metric_penalizes_different_text() -> None:
    score = compute_chrf_plus_plus("Hola mundo", "Adiós mundo")

    assert 0 < score < 100
