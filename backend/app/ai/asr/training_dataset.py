"""Manifest, WAV, and ZIP validation for private ASR datasets."""
from __future__ import annotations

import hashlib
import io
import math
import re
import stat
import unicodedata
import wave
import zipfile
from pathlib import PurePosixPath

from .metrics import normalize_text

MAX_ROWS = 1000
MAX_ZIP_BYTES = 64 * 1024 * 1024
MAX_EXPANDED_BYTES = 128 * 1024 * 1024
MAX_MEMBERS = 1000


class DatasetValidationError(ValueError):
    """Input cannot safely be accepted as an ASR dataset."""


def validate_rows(rows: object) -> list[dict[str, str]]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise DatasetValidationError("Provide between 1 and 1000 rows.")
    result = []
    identifiers = set()
    audio_paths = set()
    for row in rows:
        if not isinstance(row, dict):
            raise DatasetValidationError("Each row must be an object.")
        identifier, audio_path, transcript = row.get("id"), row.get("audio_path"), row.get("texto_quechua")
        speaker = row.get('speaker_id')
        if speaker is None or speaker == '':
            speaker = 'speaker_01'
        if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 100:
            raise DatasetValidationError("Row id must be nonblank and at most 100 characters.")
        identifier = identifier.strip()
        if identifier in identifiers:
            raise DatasetValidationError("Row IDs must be unique.")
        identifiers.add(identifier)
        validate_archive_path(audio_path)
        canonical_path = unicodedata.normalize('NFKC', audio_path).casefold()
        if canonical_path in audio_paths:
            raise DatasetValidationError('Each recording must have a unique audio_path.')
        audio_paths.add(canonical_path)
        if not audio_path.lower().endswith(".wav"):
            raise DatasetValidationError("audio_path must reference a .wav file.")
        if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 2000 or not normalize_text(transcript):
            raise DatasetValidationError("Transcript must be nonblank and at most 2000 characters.")
        if not isinstance(speaker, str) or not speaker.strip() or len(speaker) > 100:
            raise DatasetValidationError("speaker_id must be nonblank and at most 100 characters.")
        result.append({"id": identifier, "audio_path": audio_path, "texto_quechua": transcript.strip(), "speaker_id": speaker.strip()})
    return result


def validate_archive_path(path: object) -> str:
    if not isinstance(path, str) or not path or len(path) > 512 or "\\" in path or "\x00" in path or re.match(r"^[A-Za-z]:", path):
        raise DatasetValidationError("Archive paths must be safe relative POSIX paths.")
    parsed = PurePosixPath(path)
    if parsed.is_absolute() or any(part in {"", ".", ".."} for part in path.split("/")):
        raise DatasetValidationError("Archive paths must be safe relative POSIX paths.")
    return path


def decode_wav(data: bytes) -> bytes:
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            if wav.getcomptype() != "NONE" or wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 16000:
                raise DatasetValidationError("WAV must be uncompressed PCM16 mono at 16000 Hz.")
            frames = wav.getnframes()
            seconds = frames / 16000
            if not 0.25 <= seconds <= 30:
                raise DatasetValidationError("WAV duration must be between 0.25 and 30 seconds.")
            pcm = wav.readframes(frames)
            if len(pcm) != frames * 2:
                raise DatasetValidationError("WAV audio is truncated.")
            if not pcm or not any(pcm):
                raise DatasetValidationError("WAV audio must not be silent.")
            return pcm
    except (wave.Error, EOFError, OSError) as exc:
        raise DatasetValidationError("Invalid or truncated WAV file.") from exc


def inspect_archive(data: bytes, rows: list[dict[str, str]]) -> tuple[dict[str, bytes], dict]:
    if len(data) > MAX_ZIP_BYTES:
        raise DatasetValidationError("ZIP exceeds the 64 MiB upload limit.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        infos = archive.infolist()
        if len(infos) > MAX_MEMBERS:
            raise DatasetValidationError("ZIP contains more than 1000 members.")
        names, canonical_names, total = set(), set(), 0
        for info in infos:
            name = validate_archive_path(info.filename.rstrip("/") if info.is_dir() else info.filename)
            canonical = unicodedata.normalize('NFKC', name).casefold()
            if name in names or canonical in canonical_names:
                raise DatasetValidationError('ZIP contains duplicate or case-colliding paths.')
            names.add(name)
            canonical_names.add(canonical)
            if info.flag_bits & 1:
                raise DatasetValidationError("Encrypted ZIP members are not supported.")
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise DatasetValidationError("ZIP symlinks are not supported.")
            total += info.file_size
            if total > MAX_EXPANDED_BYTES:
                raise DatasetValidationError("ZIP expanded size exceeds 128 MiB.")
        required = {row["audio_path"] for row in rows}
        if not required.issubset(names):
            raise DatasetValidationError("ZIP is missing one or more referenced WAV files.")
        if any(name.lower().endswith(".wav") and name not in required for name in names):
            raise DatasetValidationError("ZIP contains unreferenced WAV files.")
        recordings, wav_by_path, hashes = [], {}, set()
        total_seconds = 0.0
        for row in rows:
            info = archive.getinfo(row["audio_path"])
            if info.file_size > 1024 * 1024:
                raise DatasetValidationError('A referenced WAV exceeds the 1 MiB per-recording limit.')
            wav_bytes = archive.read(info)
            pcm = decode_wav(wav_bytes)
            digest = hashlib.sha256(pcm).hexdigest()
            if digest in hashes:
                raise DatasetValidationError("Duplicate audio recordings are not allowed.")
            hashes.add(digest)
            total_seconds += len(pcm) / 32000
            wav_by_path[row['audio_path']] = wav_bytes
            recordings.append({"id": row["id"], "audio_path": row["audio_path"], "texto_quechua": row["texto_quechua"], "speaker_id": row["speaker_id"], "pcm_sha256": digest})
        if len(recordings) < 3:
            raise DatasetValidationError("At least three distinct recordings are required.")
        ordered = sorted(recordings, key=lambda item: (item["pcm_sha256"], item["id"]))
        splits = {"train": [], "validation": [], "test": []}
        train_count = min(max(1, math.floor(len(ordered) * .8)), len(ordered) - 2)
        validation_count = min(max(1, math.floor(len(ordered) * .1)), len(ordered) - train_count - 1)
        for index, recording in enumerate(ordered):
            split = "train" if index < train_count else "validation" if index < train_count + validation_count else "test"
            splits[split].append(recording["id"])
        summary = {"recordings": len(recordings), "seconds": round(total_seconds, 3), "speakers": len({r["speaker_id"] for r in recordings}), "split_mode": "recording_disjoint_known_speakers", **{key: len(value) for key, value in splits.items()}}
        return wav_by_path, {"recordings": recordings, "splits": splits, "summary": summary}
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, KeyError) as exc:
        raise DatasetValidationError('Invalid or unsupported ZIP archive.') from exc
    finally:
        if 'archive' in locals():
            archive.close()
