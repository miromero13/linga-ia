import json
from pathlib import Path

import pytest

from app.ai.asr.manifest import ManifestValidationError, load_manifest


def write_manifest(path: Path, rows: list[object]) -> None:
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def valid_row(sample_id: str = "sample-1") -> dict[str, object]:
    return {
        "id": sample_id,
        "language_code": "ayr",
        "audio_path": "audio/example.wav",
        "reference_text": "Jisaña",
        "variant": "central",
        "speaker_id": "speaker-placeholder",
        "notes": "Human-verified reference",
    }


def test_load_manifest_resolves_relative_audio_and_optional_fields(tmp_path: Path) -> None:
    audio_path = tmp_path / "audio" / "example.wav"
    audio_path.parent.mkdir()
    audio_path.write_bytes(b"temporary test audio")
    manifest_path = tmp_path / "manifest.jsonl"
    write_manifest(manifest_path, [valid_row()])

    samples = load_manifest(manifest_path)

    assert len(samples) == 1
    assert samples[0].audio_path == audio_path.resolve()
    assert samples[0].variant == "central"
    assert samples[0].speaker_id == "speaker-placeholder"


def test_load_manifest_rejects_malformed_json(tmp_path: Path) -> None:
    manifest_path = tmp_path / "manifest.jsonl"
    manifest_path.write_text('{"id": "sample"\n', encoding="utf-8")

    with pytest.raises(ManifestValidationError, match="Line 1: malformed JSON"):
        load_manifest(manifest_path)


def test_load_manifest_rejects_duplicate_ids(tmp_path: Path) -> None:
    audio_path = tmp_path / "audio.wav"
    audio_path.write_bytes(b"audio")
    manifest_path = tmp_path / "manifest.jsonl"
    rows = [
        {**valid_row("duplicate"), "audio_path": "audio.wav"},
        {**valid_row("duplicate"), "audio_path": "audio.wav"},
    ]
    write_manifest(manifest_path, rows)

    with pytest.raises(ManifestValidationError, match="duplicate sample id 'duplicate'"):
        load_manifest(manifest_path)


@pytest.mark.parametrize(
    ("missing_key", "expected"),
    [
        ("id", "'id' must be a non-empty string"),
        ("language_code", "'language_code' must be a non-empty string"),
        ("audio_path", "'audio_path' must be a non-empty string"),
        ("reference_text", "'reference_text' must be a string"),
    ],
)
def test_load_manifest_rejects_missing_or_invalid_required_fields(
    tmp_path: Path, missing_key: str, expected: str
) -> None:
    audio_path = tmp_path / "audio.wav"
    audio_path.write_bytes(b"audio")
    row: dict[str, object] = {**valid_row(), "audio_path": "audio.wav"}
    if missing_key == "reference_text":
        row[missing_key] = 123
    elif missing_key == "audio_path":
        row[missing_key] = ""
    else:
        row.pop(missing_key)
    manifest_path = tmp_path / "manifest.jsonl"
    write_manifest(manifest_path, [row])

    with pytest.raises(ManifestValidationError, match=expected):
        load_manifest(manifest_path)


def test_load_manifest_rejects_empty_manifest(tmp_path: Path) -> None:
    manifest_path = tmp_path / "empty.jsonl"
    manifest_path.write_text("\n  \n", encoding="utf-8")

    with pytest.raises(ManifestValidationError, match="no evaluation rows"):
        load_manifest(manifest_path)
