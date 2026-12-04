"""Deterministic lexical families and held-out partitions; no generated examples."""
import hashlib
import math
import re
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher

from .training_store import MAX_ROWS, validate_rows


def comparison_key(text: str) -> str:
    text = unicodedata.normalize('NFKC', text).casefold()
    text = text.replace('’', "'").replace('‘', "'")
    return ' '.join(re.sub(r'[^\w\s\']', ' ', text).split())


def clean_rows(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError('Provide between 1 and 5000 rows.')
    by_source, by_id = {}, {}
    for item in rows:
        # Reuse public field/language bounds, but deduplicate BEFORE enforcing
        # batch ID uniqueness. Same pair twice is harmless; conflicts are not.
        row = validate_rows([item])[0]
        source, target = comparison_key(row['source_text']), comparison_key(row['target_text'])
        if not source or not target:
            raise ValueError('Text must contain letters or numbers.')
        if source in by_source and comparison_key(by_source[source]['target_text']) != target:
            raise ValueError('Conflicting translations for the same normalized source text.')
        if row['id'] in by_id and by_id[row['id']] != (source, target):
            raise ValueError('Row IDs must be unique across different pairs.')
        by_id[row['id']] = (source, target)
        if source not in by_source or row['id'] < by_source[source]['id']:
            by_source[source] = row
    return sorted(by_source.values(), key=lambda row: (comparison_key(row['source_text']), row['id']))


def _near(left, right):
    if left == right:
        return True
    if min(len(left), len(right)) < 12:
        return False
    matcher = SequenceMatcher(None, left, right, autojunk=False)
    return matcher.quick_ratio() >= 0.8 and matcher.ratio() >= 0.8


def prepare_dataset(rows):
    cleaned = clean_rows(rows)
    parents = list(range(len(cleaned)))

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    sources = [comparison_key(row['source_text']) for row in cleaned]
    targets = [comparison_key(row['target_text']) for row in cleaned]
    for index in range(len(cleaned)):
        for previous in range(index):
            if _near(sources[index], sources[previous]) or _near(targets[index], targets[previous]):
                parents[root(index)] = root(previous)
    families = defaultdict(list)
    for index, row in enumerate(cleaned):
        families[root(index)].append(row)
    if len(families) < 3:
        raise ValueError('Provide at least three distinct phrase families for train, validation and test.')

    def family_key(family):
        canonical = '\n'.join(sorted(comparison_key(row['source_text']) for row in family))
        return hashlib.sha256(canonical.encode('utf-8')).hexdigest()

    ordered = sorted(families.values(), key=family_key)
    heldout = max(1, math.floor(len(ordered) * 0.1))
    splits = {'validation': [], 'test': [], 'train': []}
    for index, family in enumerate(ordered):
        name = 'validation' if index < heldout else 'test' if index < 2 * heldout else 'train'
        splits[name].extend(family)
    splits = {name: sorted(values, key=lambda row: row['id']) for name, values in splits.items()}
    summary = dict(received=len(rows), cleaned=len(cleaned), duplicates_removed=len(rows) - len(cleaned),
                   groups=len(ordered), **{name: len(values) for name, values in splits.items()})
    return {'splits': splits, 'summary': summary, 'rule': 'lexical-source-or-target-ratio-0.80-v1',
            'family_ids': {row['id']: family_key(family) for family in ordered for row in family}}
