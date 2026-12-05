"""Bounded, deterministic selection of Quechua-Spanish reference pairs."""

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..datasets.models import Dataset, DatasetExample

MAX_CANDIDATES = 500
MAX_REFERENCES = 50
MAX_REFERENCE_CHARS = 20000


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w]+", text.casefold(), flags=re.UNICODE))


def select_references(db: Session, utterance: str, *, patient_speaks_quechua: bool) -> list[dict[str, str]]:
    """Return oriented scalar examples; caller must finish its read transaction."""
    rows = db.execute(
        select(DatasetExample.source_text, DatasetExample.spanish_text)
        .join(Dataset, Dataset.id == DatasetExample.dataset_id)
        .where(Dataset.language == "qu", Dataset.status == "simulated")
        .order_by(Dataset.id.desc(), DatasetExample.id.asc())
        .limit(MAX_CANDIDATES)
    ).all()
    query_tokens = _tokens(utterance)
    ranked = []
    for position, (quechua, spanish) in enumerate(rows):
        source, translation = (quechua, spanish) if patient_speaks_quechua else (spanish, quechua)
        overlap = len(query_tokens & _tokens(source))
        ranked.append((-overlap, position, {"source": source, "translation": translation}))
    ranked.sort(key=lambda item: (item[0], item[1]))
    selected: list[dict[str, str]] = []
    for _, _, pair in ranked:
        if len(selected) >= MAX_REFERENCES:
            break
        candidate = [*selected, pair]
        serialized = json.dumps(candidate, ensure_ascii=False, separators=(",", ":"))
        if len(serialized) <= MAX_REFERENCE_CHARS:
            selected.append(pair)
    return selected
