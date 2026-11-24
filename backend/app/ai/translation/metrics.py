"""Deterministic chrF++ translation quality metrics."""

from collections import Counter
from collections.abc import Iterable

from ..asr.metrics import normalize_text


CHRF_CHARACTER_ORDER = range(1, 7)
CHRF_WORD_ORDER = range(1, 3)
CHRF_BETA = 2.0


def _ngrams(items: Iterable[str], order: int) -> Counter[tuple[str, ...]]:
    values = tuple(items)
    return Counter(values[index : index + order] for index in range(len(values) - order + 1))


def _f_beta(reference: Counter[tuple[str, ...]], hypothesis: Counter[tuple[str, ...]]) -> float:
    reference_total = sum(reference.values())
    hypothesis_total = sum(hypothesis.values())
    if reference_total == 0 and hypothesis_total == 0:
        return 1.0
    if reference_total == 0 or hypothesis_total == 0:
        return 0.0

    overlap = sum((reference & hypothesis).values())
    precision = overlap / hypothesis_total
    recall = overlap / reference_total
    denominator = CHRF_BETA**2 * precision + recall
    if denominator == 0:
        return 0.0
    return (1 + CHRF_BETA**2) * precision * recall / denominator


def _average_orders(
    reference_tokens: Iterable[str],
    hypothesis_tokens: Iterable[str],
    orders: Iterable[int],
) -> float:
    scores = [
        _f_beta(
            _ngrams(reference_tokens, order),
            _ngrams(hypothesis_tokens, order),
        )
        for order in orders
    ]
    return sum(scores) / len(scores)


def _character_tokens(text: str) -> tuple[str, ...]:
    normalized = normalize_text(text)
    return tuple(character for character in normalized if not character.isspace())


def _word_tokens(text: str) -> tuple[str, ...]:
    return tuple(normalize_text(text).split())


def compute_chrf_plus_plus(reference: str, hypothesis: str) -> float:
    """Return chrF++ as a 0–100 score using character and word n-grams."""

    if not isinstance(reference, str) or not isinstance(hypothesis, str):
        raise TypeError("Translation metric text must be a string.")

    character_score = _average_orders(
        _character_tokens(reference),
        _character_tokens(hypothesis),
        CHRF_CHARACTER_ORDER,
    )
    word_score = _average_orders(
        _word_tokens(reference),
        _word_tokens(hypothesis),
        CHRF_WORD_ORDER,
    )
    return round((character_score + word_score) * 50, 6)
