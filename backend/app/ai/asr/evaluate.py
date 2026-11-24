"""Command-line entrypoint for local offline ASR evaluation."""

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .manifest import ManifestValidationError, load_manifest, manifest_summary
from .runner import run_evaluation


DEFAULT_MODEL_IDS = {
    "quy": "pollitoconpapass/whisper-small-cuzco-quechua",
    "ayr": "Omar-Condori/whisper-small-aymara",
}
DEFAULT_MODEL_ID = DEFAULT_MODEL_IDS["quy"]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a local JSONL manifest or run an offline Whisper ASR evaluation."
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument(
        "--model-id",
        help="Use one model for every language (legacy compatibility option).",
    )
    parser.add_argument("--model-id-quy", default=DEFAULT_MODEL_IDS["quy"])
    parser.add_argument("--model-id-ayr", default=DEFAULT_MODEL_IDS["ayr"])
    parser.add_argument("--device", default="cpu")
    parser.add_argument(
        "--output",
        type=Path,
        help="Explicit local path where the JSON report should be written.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the manifest and print its summary without loading ASR dependencies or a model.",
    )
    return parser


def _print_json(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def _write_report(output_path: Path, report: dict[str, object]) -> None:
    try:
        output_path.expanduser().write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise RuntimeError(f"Could not write report to '{output_path}': {exc}") from exc


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        samples = load_manifest(args.manifest)
    except ManifestValidationError as exc:
        print(f"Manifest validation failed: {exc}", file=sys.stderr)
        return 2

    if args.validate_only:
        summary = manifest_summary(samples)
        summary["manifest"] = str(args.manifest.expanduser().resolve())
        _print_json(summary)
        return 0

    try:
        from .whisper import WhisperAdapter, WhisperAdapterError

        model_ids = {
            "quy": args.model_id or args.model_id_quy,
            "ayr": args.model_id or args.model_id_ayr,
        }
        adapter = WhisperAdapter(model_ids=model_ids, device=args.device)
        adapter.load_languages(sample.language_code for sample in samples)
        report = run_evaluation(adapter, samples)
        if args.output is not None:
            _write_report(args.output, report)
    except (WhisperAdapterError, RuntimeError) as exc:
        print(f"ASR evaluation failed: {exc}", file=sys.stderr)
        return 2

    if report["evaluated_samples"] == 0:
        print(
            "ASR evaluation failed: no sample was evaluated; no score was produced.",
            file=sys.stderr,
        )
        _print_json(report)
        return 3

    _print_json(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
