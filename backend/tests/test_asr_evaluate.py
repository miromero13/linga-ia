import json
from pathlib import Path
import sys

from app.ai.asr.evaluate import _parser, main


def test_parser_accepts_per_language_model_ids() -> None:
    args = _parser().parse_args(
        [
            "--manifest",
            "manifest.jsonl",
            "--model-id-quy",
            "quechua-model",
            "--model-id-ayr",
            "aymara-model",
        ]
    )

    assert args.model_id_quy == "quechua-model"
    assert args.model_id_ayr == "aymara-model"


def test_validate_only_does_not_import_heavy_dependencies(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    audio_path = tmp_path / "audio.wav"
    audio_path.write_bytes(b"temporary test audio")
    manifest_path = tmp_path / "manifest.jsonl"
    manifest_path.write_text(
        json.dumps(
            {
                "id": "sample-1",
                "language_code": "ayr",
                "audio_path": "audio.wav",
                "reference_text": "Jisaña",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    for module_name in ("torch", "soundfile", "transformers"):
        monkeypatch.setitem(sys.modules, module_name, None)

    assert main(["--manifest", str(manifest_path), "--validate-only"]) == 0

    captured = capsys.readouterr()
    summary = json.loads(captured.out)
    assert summary["samples"] == 1
    assert summary["languages"] == {"ayr": 1}
    assert captured.err == ""
