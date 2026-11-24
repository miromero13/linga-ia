import json
from pathlib import Path

from app.ai.translation.evaluate import main


def test_translation_evaluation_writes_reproducible_report(tmp_path: Path, capsys) -> None:
    manifest = tmp_path / "translation.jsonl"
    manifest.write_text(
        "\n".join(
            [
                json.dumps({
                    "id": "sample-1",
                    "language_code": "quy",
                    "reference_text": "Hola mundo",
                    "hypothesis_text": "Hola mundo",
                }),
                json.dumps({
                    "id": "sample-2",
                    "language_code": "ayr",
                    "reference_text": "Buenos días",
                    "hypothesis_text": "Buenas tardes",
                }),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "report.json"

    assert main(["--manifest", str(manifest), "--output", str(output)]) == 0

    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["samples_total"] == 2
    assert report["evaluated_samples"] == 2
    assert report["by_language"]["quy"]["samples"] == 1
    assert 0 < report["overall"]["chrf_plus_plus"] <= 100
    assert capsys.readouterr().err == ""
