import json
from pathlib import Path

from app.ai.asr.manifest import load_manifest
from app.ai.asr.runner import run_evaluation


class FakeAdapter:
    name = "fake"

    def __init__(self, outputs: dict[str, str]) -> None:
        self.outputs = outputs

    def transcribe(self, audio_path: Path, language_code: str) -> str:
        del language_code
        output = self.outputs[audio_path.name]
        if output.startswith("ERROR:"):
            raise RuntimeError(output.removeprefix("ERROR:"))
        return output


def test_runner_reports_sample_and_language_variant_aggregates(tmp_path: Path) -> None:
    audio_paths = {}
    rows = []
    for index, (language, variant, reference, output) in enumerate(
        [
            ("ayr", "central", "áyllu", "AYLLU"),
            ("ayr", "central", "ayllu runa", "ayllu"),
            ("quy", "southern", "allin", "ERROR:" + "x" * 800),
            ("ayr", "central", "sumaq", "ERROR:second failure"),
        ],
        start=1,
    ):
        audio_path = tmp_path / f"audio-{index}.wav"
        audio_path.write_bytes(b"temporary test audio")
        audio_paths[audio_path.name] = output
        rows.append(
            {
                "id": f"sample-{index}",
                "language_code": language,
                "audio_path": audio_path.name,
                "reference_text": reference,
                "variant": variant,
                "speaker_id": f"speaker-{index}",
            }
        )
    manifest_path = tmp_path / "manifest.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )

    report = run_evaluation(FakeAdapter(audio_paths), load_manifest(manifest_path), max_errors=1)

    assert report["adapter"] == "fake"
    assert report["samples_total"] == 4
    assert report["evaluated_samples"] == 2
    assert report["failed_samples"] == 2
    assert report["overall"]["word_edit_distance"] == 2
    assert report["overall"]["reference_word_count"] == 3
    assert report["overall"]["wer"] == 2 / 3
    assert report["by_language"]["ayr"]["total_samples"] == 3
    assert report["by_language"]["ayr"]["evaluated_samples"] == 2
    assert report["by_language"]["quy"]["failed_samples"] == 1
    assert report["by_variant"]["central"]["failed_samples"] == 1
    assert len(report["samples"]) == 2
    assert len(report["errors"]) == 1
    assert report["errors_suppressed"] == 1
    assert len(report["errors"][0]["error"]) == 500


def test_runner_does_not_report_a_score_when_every_sample_fails(tmp_path: Path) -> None:
    audio_path = tmp_path / "audio.wav"
    audio_path.write_bytes(b"temporary test audio")
    manifest_path = tmp_path / "manifest.jsonl"
    manifest_path.write_text(
        json.dumps(
            {
                "id": "sample-1",
                "language_code": "ayr",
                "audio_path": audio_path.name,
                "reference_text": "ayllu",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    report = run_evaluation(
        FakeAdapter({audio_path.name: "ERROR:model failure"}),
        load_manifest(manifest_path),
    )

    assert report["has_score"] is False
    assert report["overall"]["wer"] is None
    assert report["overall"]["cer"] is None
