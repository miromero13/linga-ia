"""Evaluation orchestration independent of any ASR runtime."""

from dataclasses import dataclass
from typing import Any, Iterable

from .contracts import ASRAdapter
from .manifest import ManifestSample, UNSPECIFIED_GROUP
from .metrics import ErrorMetrics, compute_error_metrics


MAX_ERROR_MESSAGE_LENGTH = 500
DEFAULT_MAX_ERRORS = 25


@dataclass
class _Aggregate:
    total_samples: int = 0
    evaluated_samples: int = 0
    failed_samples: int = 0
    word_edit_distance: int = 0
    character_edit_distance: int = 0
    reference_word_count: int = 0
    hypothesis_word_count: int = 0
    reference_character_count: int = 0
    hypothesis_character_count: int = 0

    def add_sample(self) -> None:
        self.total_samples += 1

    def add_failure(self) -> None:
        self.failed_samples += 1

    def add_metrics(self, metrics: ErrorMetrics) -> None:
        self.evaluated_samples += 1
        self.word_edit_distance += metrics.word_edit_distance
        self.character_edit_distance += metrics.character_edit_distance
        self.reference_word_count += metrics.reference_word_count
        self.hypothesis_word_count += metrics.hypothesis_word_count
        self.reference_character_count += metrics.reference_character_count
        self.hypothesis_character_count += metrics.hypothesis_character_count

    @staticmethod
    def _rate(edit_distance: int, reference_count: int) -> float | None:
        if reference_count == 0:
            return 0.0 if edit_distance == 0 else None
        return edit_distance / reference_count

    def to_dict(self) -> dict[str, Any]:
        wer = (
            self._rate(self.word_edit_distance, self.reference_word_count)
            if self.evaluated_samples
            else None
        )
        cer = (
            self._rate(self.character_edit_distance, self.reference_character_count)
            if self.evaluated_samples
            else None
        )
        return {
            "total_samples": self.total_samples,
            "evaluated_samples": self.evaluated_samples,
            "failed_samples": self.failed_samples,
            "wer": wer,
            "cer": cer,
            "word_edit_distance": self.word_edit_distance,
            "character_edit_distance": self.character_edit_distance,
            "reference_word_count": self.reference_word_count,
            "hypothesis_word_count": self.hypothesis_word_count,
            "reference_character_count": self.reference_character_count,
            "hypothesis_character_count": self.hypothesis_character_count,
        }


def _group_key(value: str | None) -> str:
    return value or UNSPECIFIED_GROUP


def _add_group_sample(groups: dict[str, _Aggregate], key: str) -> _Aggregate:
    aggregate = groups.setdefault(key, _Aggregate())
    aggregate.add_sample()
    return aggregate


def _bounded_error(error: Exception) -> str:
    message = str(error).strip() or error.__class__.__name__
    if len(message) <= MAX_ERROR_MESSAGE_LENGTH:
        return message
    return f"{message[: MAX_ERROR_MESSAGE_LENGTH - 1]}…"


def run_evaluation(
    adapter: ASRAdapter,
    samples: Iterable[ManifestSample],
    *,
    max_errors: int = DEFAULT_MAX_ERRORS,
) -> dict[str, Any]:
    """Evaluate samples and return a JSON-serializable report.

    One sample failure is recorded and evaluation continues. Errors are capped
    by ``max_errors`` and each message is bounded. Adapter initialization is
    intentionally outside this loop so an initialization failure remains a
    clear whole-evaluation error instead of a misleading partial score.
    """

    if max_errors < 0:
        raise ValueError("max_errors must be zero or greater.")

    sample_list = list(samples)
    adapter_name = str(getattr(adapter, "name", adapter.__class__.__name__))
    overall = _Aggregate()
    by_language: dict[str, _Aggregate] = {}
    by_variant: dict[str, _Aggregate] = {}
    by_speaker: dict[str, _Aggregate] = {}
    sample_results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    suppressed_error_count = 0

    for sample in sample_list:
        overall.add_sample()
        language_aggregate = _add_group_sample(by_language, sample.language_code)
        variant_aggregate = _add_group_sample(by_variant, _group_key(sample.variant))
        speaker_aggregate = (
            _add_group_sample(by_speaker, _group_key(sample.speaker_id))
            if sample.speaker_id
            else None
        )

        try:
            hypothesis = adapter.transcribe(sample.audio_path, sample.language_code)
            if not isinstance(hypothesis, str):
                raise TypeError("ASR adapter returned a non-string hypothesis.")
            metrics = compute_error_metrics(sample.reference_text, hypothesis)
        except Exception as exc:
            overall.add_failure()
            language_aggregate.add_failure()
            variant_aggregate.add_failure()
            if speaker_aggregate is not None:
                speaker_aggregate.add_failure()
            if len(errors) < max_errors:
                errors.append({"id": sample.id, "error": _bounded_error(exc)})
            else:
                suppressed_error_count += 1
            continue

        overall.add_metrics(metrics)
        language_aggregate.add_metrics(metrics)
        variant_aggregate.add_metrics(metrics)
        if speaker_aggregate is not None:
            speaker_aggregate.add_metrics(metrics)
        sample_results.append(
            {
                "id": sample.id,
                "language_code": sample.language_code,
                "variant": sample.variant,
                "speaker_id": sample.speaker_id,
                "hypothesis": hypothesis,
                "metrics": metrics.to_dict(),
            }
        )

    report: dict[str, Any] = {
        "adapter": adapter_name,
        "samples_total": len(sample_list),
        "evaluated_samples": overall.evaluated_samples,
        "failed_samples": overall.failed_samples,
        "has_score": overall.evaluated_samples > 0,
        "overall": overall.to_dict(),
        "by_language": {
            key: value.to_dict() for key, value in sorted(by_language.items())
        },
        "by_variant": {
            key: value.to_dict() for key, value in sorted(by_variant.items())
        },
        "by_speaker": {
            key: value.to_dict() for key, value in sorted(by_speaker.items())
        },
        "samples": sample_results,
        "errors": errors,
        "errors_suppressed": suppressed_error_count,
    }
    model_id = getattr(adapter, "model_id", None)
    if isinstance(model_id, str) and model_id:
        report["model_id"] = model_id
    model_ids = getattr(adapter, "model_ids", None)
    if isinstance(model_ids, dict):
        report["model_ids"] = {
            str(language_code): str(model_name)
            for language_code, model_name in sorted(model_ids.items())
            if isinstance(model_name, str) and model_name
        }
    return report
