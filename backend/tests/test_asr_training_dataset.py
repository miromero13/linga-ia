import io
import wave
import zipfile

import pytest

from app.ai.asr.training_dataset import decode_wav, validate_rows, DatasetValidationError, inspect_archive


def wav_bytes(samples=4000):
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x01\x00" * samples)
    return out.getvalue()


def test_decodes_only_valid_pcm16_mono_16khz_wav():
    assert len(decode_wav(wav_bytes())) == 8000
    with pytest.raises(DatasetValidationError):
        decode_wav(b"not a wav")


def test_rows_are_bounded_and_normalized():
    rows = validate_rows([{"id": "a", "audio_path": "a.wav", "texto_quechua": "hola"}])
    assert rows == [{"id": "a", "audio_path": "a.wav", "texto_quechua": "hola", "speaker_id": "speaker_01"}]
    with pytest.raises(DatasetValidationError):
        validate_rows([])


def test_three_distinct_recordings_populate_all_disjoint_splits():
    rows = validate_rows([{"id": str(i), "audio_path": f"{i}.wav", "texto_quechua": f"texto {i}"} for i in range(3)])
    archive_bytes = io.BytesIO()
    with zipfile.ZipFile(archive_bytes, "w") as archive:
        for i, row in enumerate(rows):
            archive.writestr(row["audio_path"], wav_bytes(samples=4000 + i))
    _, details = inspect_archive(archive_bytes.getvalue(), rows)
    assert all(details["splits"][name] for name in ("train", "validation", "test"))
    assert sum(len(ids) for ids in details["splits"].values()) == 3
