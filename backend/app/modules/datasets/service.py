"""Validate complete CSV imports before atomically persisting corpus examples."""

import csv
import io
import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Dataset, DatasetExample

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000
LANGUAGES = {"qu", "gn", "ay"}
REQUIRED_COLUMNS = {"texto_origen", "texto_espanol"}
ALLOWED_COLUMNS = REQUIRED_COLUMNS | {"audio_path"}


def _invalid(message: str) -> HTTPException:
    return HTTPException(status_code=422, detail=message)


def _safe_name(filename: str) -> str:
    normalized = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if len(filename) > 160 or not normalized.lower().endswith(".csv"):
        raise _invalid("El nombre del archivo debe tener máximo 160 caracteres y extensión .csv.")
    stem = normalized[:-4].strip()
    stem = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", stem).strip(" .")
    if not stem:
        raise _invalid("El nombre del archivo CSV no es válido.")
    return stem[:156]


def _parse_csv(csv_text: str) -> list[tuple[str, str, str]]:
    if len(csv_text.encode("utf-8")) > MAX_BYTES:
        raise _invalid("El CSV supera el límite de 2 MiB.")
    content = csv_text.lstrip("\ufeff")
    try:
        sample = content[:8192]
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;").delimiter
        except csv.Error:
            first_line = next((line for line in sample.splitlines() if line.strip()), "")
            delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
        reader = csv.reader(io.StringIO(content, newline=""), delimiter=delimiter, strict=True)
        header = next(reader, None)
        if header is None:
            raise _invalid("El CSV está vacío; se requieren las columnas texto_origen y texto_espanol.")
        header = [value.strip() for value in header]
        if len(set(header)) != len(header):
            raise _invalid("El CSV contiene encabezados duplicados.")
        unknown = set(header) - ALLOWED_COLUMNS
        if unknown:
            raise _invalid("El CSV contiene columnas desconocidas.")
        missing = REQUIRED_COLUMNS - set(header)
        if missing:
            raise _invalid("Faltan las columnas requeridas texto_origen y texto_espanol.")
        indices = {name: header.index(name) for name in header}
        rows: list[tuple[str, str, str]] = []
        for values in reader:
            row_number = reader.line_num
            if not any(value.strip() for value in values):
                continue
            if len(values) != len(header):
                raise _invalid(f"La fila {row_number} tiene un número de campos incorrecto.")
            source = values[indices["texto_origen"]].strip()
            spanish = values[indices["texto_espanol"]].strip()
            audio = values[indices["audio_path"]].strip() if "audio_path" in indices else ""
            if not source or not spanish:
                raise _invalid(f"La fila {row_number} debe incluir texto_origen y texto_espanol.")
            if len(source) > 4000 or len(spanish) > 4000:
                raise _invalid(f"La fila {row_number} supera el límite de 4000 caracteres por texto.")
            if len(audio) > 1000:
                raise _invalid(f"La fila {row_number} supera el límite de 1000 caracteres de audio_path.")
            rows.append((source, spanish, audio))
            if len(rows) > MAX_ROWS:
                raise _invalid("El CSV supera el límite de 5000 filas de datos.")
    except csv.Error as exc:
        line = getattr(reader, "line_num", 1)
        raise _invalid(f"El CSV no es válido cerca de la fila {line}.") from exc
    return rows


def list_datasets(db: Session) -> list[Dataset]:
    return list(db.scalars(select(Dataset).order_by(Dataset.created_at.desc(), Dataset.id.desc())).all())


def import_dataset(db: Session, language: str, filename: str, csv_text: str) -> Dataset:
    if language not in LANGUAGES:
        raise _invalid("El idioma debe ser qu, gn o ay.")
    name = _safe_name(filename)
    rows = _parse_csv(csv_text)
    if not rows:
        raise _invalid("El CSV debe incluir al menos una fila con ambos textos.")
    dataset = Dataset(
        name=name,
        language=language,
        phrase_count=len(rows),
        word_count=sum(len(source.split()) for source, _, _ in rows),
        status="simulated",
    )
    dataset.examples = [DatasetExample(source_text=source, spanish_text=spanish, audio_path=audio) for source, spanish, audio in rows]
    try:
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
    except Exception:
        db.rollback()
        raise
    return dataset
