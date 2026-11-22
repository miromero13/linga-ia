"""Validation and transient loading of local JSONL evaluation manifests."""

from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any


UNSPECIFIED_GROUP = "(unspecified)"


class ManifestValidationError(ValueError):
    """Raised when a manifest cannot be safely evaluated."""


@dataclass(frozen=True)
class ManifestSample:
    """One validated local evaluation sample."""

    id: str
    language_code: str
    audio_path: Path
    reference_text: str
    variant: str | None = None
    speaker_id: str | None = None
    notes: str | None = None


def _required_string(row: dict[str, Any], key: str, line_number: int) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ManifestValidationError(
            f"Line {line_number}: '{key}' must be a non-empty string."
        )
    return value.strip()


def _optional_string(
    row: dict[str, Any], key: str, line_number: int
) -> str | None:
    if key not in row:
        return None
    value = row[key]
    if not isinstance(value, str):
        raise ManifestValidationError(
            f"Line {line_number}: optional '{key}' must be a string when provided."
        )
    return value.strip() or None


def _resolve_audio_path(
    raw_audio_path: str, manifest_path: Path, line_number: int, sample_id: str
) -> Path:
    path = Path(raw_audio_path).expanduser()
    resolved = (path if path.is_absolute() else manifest_path.parent / path).resolve()
    if not resolved.exists():
        raise ManifestValidationError(
            f"Line {line_number} (id '{sample_id}'): audio_path does not exist: {resolved}"
        )
    if not resolved.is_file():
        raise ManifestValidationError(
            f"Line {line_number} (id '{sample_id}'): audio_path is not a regular file: {resolved}"
        )
    return resolved


def load_manifest(manifest_path: str | Path) -> list[ManifestSample]:
    """Load and validate a UTF-8 JSONL manifest without copying its audio.

    Blank lines are ignored. Every remaining line must be a JSON object with
    unique non-empty ``id``, ``language_code``, ``audio_path``, and string
    ``reference_text`` fields. Relative audio paths are resolved from the
    manifest directory and must point to regular files.
    """

    path = Path(manifest_path).expanduser().resolve()
    if not path.exists():
        raise ManifestValidationError(f"Manifest does not exist: {path}")
    if not path.is_file():
        raise ManifestValidationError(f"Manifest is not a regular file: {path}")

    try:
        contents = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ManifestValidationError(
            f"Manifest is not valid UTF-8: {path}"
        ) from exc
    except OSError as exc:
        raise ManifestValidationError(f"Could not read manifest {path}: {exc}") from exc

    samples: list[ManifestSample] = []
    seen_ids: set[str] = set()
    for line_number, raw_line in enumerate(contents.splitlines(), start=1):
        if not raw_line.strip():
            continue
        try:
            row = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            raise ManifestValidationError(
                f"Line {line_number}: malformed JSON ({exc.msg} at column {exc.colno})."
            ) from exc
        if not isinstance(row, dict):
            raise ManifestValidationError(
                f"Line {line_number}: each manifest row must be a JSON object."
            )

        sample_id = _required_string(row, "id", line_number)
        if sample_id in seen_ids:
            raise ManifestValidationError(
                f"Line {line_number}: duplicate sample id '{sample_id}'."
            )
        seen_ids.add(sample_id)

        language_code = _required_string(row, "language_code", line_number)
        raw_audio_path = _required_string(row, "audio_path", line_number)
        reference_text = row.get("reference_text")
        if not isinstance(reference_text, str):
            raise ManifestValidationError(
                f"Line {line_number}: 'reference_text' must be a string; an empty string is allowed."
            )

        samples.append(
            ManifestSample(
                id=sample_id,
                language_code=language_code,
                audio_path=_resolve_audio_path(
                    raw_audio_path, path, line_number, sample_id
                ),
                reference_text=reference_text,
                variant=_optional_string(row, "variant", line_number),
                speaker_id=_optional_string(row, "speaker_id", line_number),
                notes=_optional_string(row, "notes", line_number),
            )
        )

    if not samples:
        raise ManifestValidationError(
            f"Manifest contains no evaluation rows: {path}. Add at least one JSON object row."
        )
    return samples


def manifest_summary(samples: list[ManifestSample]) -> dict[str, object]:
    """Return a concise deterministic summary for validation-only workflows."""

    return {
        "samples": len(samples),
        "languages": dict(sorted(Counter(sample.language_code for sample in samples).items())),
        "variants": dict(
            sorted(
                Counter(sample.variant or UNSPECIFIED_GROUP for sample in samples).items()
            )
        ),
    }
