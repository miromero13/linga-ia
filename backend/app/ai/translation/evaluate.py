"""Command-line entrypoint for reproducible offline chrF++ evaluation."""

from dataclasses import dataclass
import argparse
import json
from pathlib import Path
import sys
from typing import Any, Sequence

from .metrics import compute_chrf_plus_plus


class TranslationManifestError(ValueError):
    """Raised when a translation evaluation manifest is invalid."""


@dataclass(frozen=True)
class TranslationSample:
    id: str
    language_code: str
    reference_text: str
    hypothesis_text: str


def _required_string(row: dict[str, Any], key: str, line_number: int) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TranslationManifestError(
            f"Line {line_number}: '{key}' must be a non-empty string."
        )
    return value.strip()


def load_manifest(path: str | Path) -> list[TranslationSample]:
    manifest_path = Path(path).expanduser().resolve()
    if not manifest_path.is_file():
        raise TranslationManifestError(f"Manifest is not a regular file: {manifest_path}")
    try:
        contents = manifest_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise TranslationManifestError(f"Could not read manifest {manifest_path}: {exc}") from exc

    samples: list[TranslationSample] = []
    seen_ids: set[str] = set()
    for line_number, raw_line in enumerate(contents.splitlines(), start=1):
        if not raw_line.strip():
            continue
        try:
            row = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            raise TranslationManifestError(
                f"Line {line_number}: malformed JSON ({exc.msg} at column {exc.colno})."
            ) from exc
        if not isinstance(row, dict):
            raise TranslationManifestError(f"Line {line_number}: each row must be a JSON object.")

        sample_id = _required_string(row, "id", line_number)
        if sample_id in seen_ids:
            raise TranslationManifestError(f"Line {line_number}: duplicate sample id '{sample_id}'.")
        seen_ids.add(sample_id)
        samples.append(
            TranslationSample(
                id=sample_id,
                language_code=_required_string(row, "language_code", line_number),
                reference_text=_required_string(row, "reference_text", line_number),
                hypothesis_text=_required_string(row, "hypothesis_text", line_number),
            )
        )

    if not samples:
        raise TranslationManifestError(f"Manifest contains no evaluation rows: {manifest_path}")
    return samples


def evaluate_samples(samples: list[TranslationSample]) -> dict[str, object]:
    results: list[dict[str, object]] = []
    by_language: dict[str, list[float]] = {}
    for sample in samples:
        score = compute_chrf_plus_plus(sample.reference_text, sample.hypothesis_text)
        by_language.setdefault(sample.language_code, []).append(score)
        results.append(
            {
                "id": sample.id,
                "language_code": sample.language_code,
                "chrf_plus_plus": score,
            }
        )

    overall_score = sum(item["chrf_plus_plus"] for item in results) / len(results)
    return {
        "samples_total": len(samples),
        "evaluated_samples": len(results),
        "overall": {"chrf_plus_plus": round(overall_score, 6), "samples": len(results)},
        "by_language": {
            language_code: {
                "chrf_plus_plus": round(sum(scores) / len(scores), 6),
                "samples": len(scores),
            }
            for language_code, scores in sorted(by_language.items())
        },
        "samples": results,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluate source-to-Spanish translation hypotheses with chrF++."
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the manifest and print its sample/language summary without scoring.",
    )
    return parser


def _print_json(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        samples = load_manifest(args.manifest)
    except TranslationManifestError as exc:
        print(f"Translation manifest validation failed: {exc}", file=sys.stderr)
        return 2

    if args.validate_only:
        _print_json(
            {
                "manifest": str(args.manifest.expanduser().resolve()),
                "samples": len(samples),
                "languages": sorted({sample.language_code for sample in samples}),
            }
        )
        return 0

    report = evaluate_samples(samples)
    if args.output is not None:
        try:
            args.output.expanduser().write_text(
                json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            print(f"Could not write report to '{args.output}': {exc}", file=sys.stderr)
            return 2
    _print_json(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
