"""Unicode-safe, deterministic ASR error metrics."""

from dataclasses import asdict, dataclass
import unicodedata
from collections.abc import Sequence


_APOSTROPHE_CHARACTERS = frozenset({"'", "\u2018", "\u2019", "\u02bc", "\uff07"})


def _is_text_character(character: str) -> bool:
    """Return whether a character belongs to a token we should score."""

    return character.isalnum() or unicodedata.category(character).startswith("M")


def normalize_text(text: str) -> str:
    """Normalize text without removing language-relevant letters or diacritics.

    Text is NFC-normalized and case-folded. Curly and modifier apostrophes are
    represented as ASCII apostrophes. Letters, numbers, combining marks, and
    apostrophes adjacent to token characters are retained; other punctuation
    becomes whitespace. The result has collapsed whitespace and is suitable
    for deterministic WER and CER calculations.
    """

    if not isinstance(text, str):
        raise TypeError("ASR metric text must be a string.")

    normalized = unicodedata.normalize("NFC", text).casefold()
    output: list[str] = []
    for index, character in enumerate(normalized):
        if _is_text_character(character):
            output.append(character)
            continue

        if character in _APOSTROPHE_CHARACTERS:
            previous = normalized[index - 1] if index > 0 else ""
            following = normalized[index + 1] if index + 1 < len(normalized) else ""
            if _is_text_character(previous) or _is_text_character(following):
                output.append("'")
                continue

        output.append(" ")

    return " ".join("".join(output).split())


def _edit_distance(reference: Sequence[str], hypothesis: Sequence[str]) -> int:
    """Calculate Levenshtein distance with a deterministic dynamic program."""

    previous = list(range(len(hypothesis) + 1))
    for reference_index, reference_item in enumerate(reference, start=1):
        current = [reference_index]
        for hypothesis_index, hypothesis_item in enumerate(hypothesis, start=1):
            substitution_cost = reference_item != hypothesis_item
            current.append(
                min(
                    current[-1] + 1,
                    previous[hypothesis_index] + 1,
                    previous[hypothesis_index - 1] + substitution_cost,
                )
            )
        previous = current
    return previous[-1]


def _error_rate(edit_distance: int, reference_count: int) -> float | None:
    """Return a rate, or ``None`` when its non-empty denominator is undefined."""

    if reference_count == 0:
        return 0.0 if edit_distance == 0 else None
    return edit_distance / reference_count


@dataclass(frozen=True)
class ErrorMetrics:
    """Structured WER/CER data for one reference and one hypothesis.

    WER and CER use normalized words and normalized non-whitespace characters.
    If the reference is empty and the hypothesis is also empty, the rate is
    ``0.0``. If the reference is empty but the hypothesis is not, the rate is
    ``None`` because the conventional denominator is zero; the edit distance
    and hypothesis count still expose the insertion error explicitly.
    """

    normalized_reference: str
    normalized_hypothesis: str
    wer: float | None
    cer: float | None
    word_edit_distance: int
    character_edit_distance: int
    reference_word_count: int
    hypothesis_word_count: int
    reference_character_count: int
    hypothesis_character_count: int

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation."""

        return asdict(self)


def compute_error_metrics(reference: str, hypothesis: str) -> ErrorMetrics:
    """Compute deterministic WER and CER after Unicode-safe normalization."""

    normalized_reference = normalize_text(reference)
    normalized_hypothesis = normalize_text(hypothesis)
    reference_words = normalized_reference.split()
    hypothesis_words = normalized_hypothesis.split()
    reference_characters = tuple(
        character for character in normalized_reference if not character.isspace()
    )
    hypothesis_characters = tuple(
        character for character in normalized_hypothesis if not character.isspace()
    )
    word_edit_distance = _edit_distance(reference_words, hypothesis_words)
    character_edit_distance = _edit_distance(
        reference_characters, hypothesis_characters
    )

    return ErrorMetrics(
        normalized_reference=normalized_reference,
        normalized_hypothesis=normalized_hypothesis,
        wer=_error_rate(word_edit_distance, len(reference_words)),
        cer=_error_rate(character_edit_distance, len(reference_characters)),
        word_edit_distance=word_edit_distance,
        character_edit_distance=character_edit_distance,
        reference_word_count=len(reference_words),
        hypothesis_word_count=len(hypothesis_words),
        reference_character_count=len(reference_characters),
        hypothesis_character_count=len(hypothesis_characters),
    )
