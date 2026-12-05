"""WER and chrF++ evaluation metrics for speech recognition and translation.

Implemented with standard library primitives so evaluation works consistently
across local and CI environments without extra runtime dependencies.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re
import unicodedata


_WORD_RE = re.compile(r"[^\W_]+(?:'[^\W_]+)*", flags=re.UNICODE)


def normalize_text(text: str) -> str:
    """Normalize Unicode, lowercase, and collapse whitespace for fair scoring."""
    normalized = unicodedata.normalize("NFC", text).casefold()
    return " ".join(normalized.split())


def tokenize_words(text: str) -> list[str]:
    """Extract normalized word tokens, preserving internal apostrophes (e.g. k'iriykita)."""
    normalized = unicodedata.normalize("NFC", text).casefold()
    return _WORD_RE.findall(normalized)


def _levenshtein_distance(reference: list[str], hypothesis: list[str]) -> int:
    if not reference:
        return len(hypothesis)
    if not hypothesis:
        return len(reference)
    previous = list(range(len(hypothesis) + 1))
    for i, ref_token in enumerate(reference, start=1):
        current = [i]
        for j, hyp_token in enumerate(hypothesis, start=1):
            cost = 0 if ref_token == hyp_token else 1
            current.append(
                min(
                    previous[j] + 1,      # deletion
                    current[j - 1] + 1,   # insertion
                    previous[j - 1] + cost,  # substitution
                )
            )
        previous = current
    return previous[-1]


@dataclass(frozen=True)
class WerResult:
    wer: float
    edits: int
    reference_words: int


def compute_wer(reference: str, hypothesis: str) -> WerResult:
    """Compute Word Error Rate (0.0 = exact match; can exceed 1.0 on heavy insertions)."""
    ref_tokens = tokenize_words(reference)
    hyp_tokens = tokenize_words(hypothesis)
    edits = _levenshtein_distance(ref_tokens, hyp_tokens)
    if not ref_tokens:
        return WerResult(wer=0.0 if not hyp_tokens else 1.0, edits=edits, reference_words=0)
    return WerResult(wer=edits / len(ref_tokens), edits=edits, reference_words=len(ref_tokens))


def corpus_wer(pairs: list[tuple[str, str]]) -> WerResult:
    """Compute corpus-level WER across (reference, hypothesis) pairs."""
    total_edits = 0
    total_ref_words = 0
    for reference, hypothesis in pairs:
        result = compute_wer(reference, hypothesis)
        total_edits += result.edits
        total_ref_words += result.reference_words
    if total_ref_words == 0:
        return WerResult(wer=0.0 if total_edits == 0 else 1.0, edits=total_edits, reference_words=0)
    return WerResult(wer=total_edits / total_ref_words, edits=total_edits, reference_words=total_ref_words)


def _char_ngrams(text: str, n: int) -> Counter[str]:
    compact = "".join(text.split())
    if len(compact) < n:
        return Counter()
    return Counter(compact[i : i + n] for i in range(len(compact) - n + 1))


def _word_ngrams(tokens: list[str], n: int) -> Counter[tuple[str, ...]]:
    if len(tokens) < n:
        return Counter()
    return Counter(tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1))


def _ngram_overlap(ref_counts: Counter, hyp_counts: Counter) -> tuple[int, int, int]:
    matches = sum((ref_counts & hyp_counts).values())
    return matches, sum(ref_counts.values()), sum(hyp_counts.values())


@dataclass(frozen=True)
class ChrfResult:
    score: float  # 0.0 .. 100.0 (standard sacreBLEU scale)
    precision: float
    recall: float


def corpus_chrf_pp(
    pairs: list[tuple[str, str]],
    *,
    char_order: int = 6,
    word_order: int = 2,
    beta: float = 2.0,
) -> ChrfResult:
    """Compute chrF++ (Popovic 2017) on a 0-100 scale.

    Uses character n-grams 1..char_order and word n-grams 1..word_order with
    F-beta weighting (default beta=2.0, standard chrF++).
    """
    if not pairs:
        return ChrfResult(score=0.0, precision=0.0, recall=0.0)

    total_orders = char_order + word_order
    precision_sum = 0.0
    recall_sum = 0.0

    for n in range(1, char_order + 1):
        matches = ref_total = hyp_total = 0
        for reference, hypothesis in pairs:
            m, r, h = _ngram_overlap(
                _char_ngrams(normalize_text(reference), n),
                _char_ngrams(normalize_text(hypothesis), n),
            )
            matches += m
            ref_total += r
            hyp_total += h
        precision_sum += (matches / hyp_total) if hyp_total > 0 else 0.0
        recall_sum += (matches / ref_total) if ref_total > 0 else 0.0

    for n in range(1, word_order + 1):
        matches = ref_total = hyp_total = 0
        for reference, hypothesis in pairs:
            m, r, h = _ngram_overlap(
                _word_ngrams(tokenize_words(reference), n),
                _word_ngrams(tokenize_words(hypothesis), n),
            )
            matches += m
            ref_total += r
            hyp_total += h
        precision_sum += (matches / hyp_total) if hyp_total > 0 else 0.0
        recall_sum += (matches / ref_total) if ref_total > 0 else 0.0

    avg_precision = precision_sum / total_orders
    avg_recall = recall_sum / total_orders
    if avg_precision == 0.0 and avg_recall == 0.0:
        return ChrfResult(score=0.0, precision=0.0, recall=0.0)

    beta_sq = beta * beta
    f_score = (1.0 + beta_sq) * (avg_precision * avg_recall) / (beta_sq * avg_precision + avg_recall)
    return ChrfResult(score=f_score * 100.0, precision=avg_precision * 100.0, recall=avg_recall * 100.0)


def compute_chrf_pp(reference: str, hypothesis: str, *, char_order: int = 6, word_order: int = 2, beta: float = 2.0) -> ChrfResult:
    """Compute sentence-level chrF++ on a 0-100 scale."""
    return corpus_chrf_pp([(reference, hypothesis)], char_order=char_order, word_order=word_order, beta=beta)
