"""Preparation is deterministic and never splits lexical near-duplicate families."""
import pytest

from app.ai.translation.training_dataset import clean_rows, prepare_dataset


def row(index, source, target):
    return dict(id=str(index), source_language='quy', source_text=source, target_language='es', target_text=target)


def examples():
    return [row(1, 'Umay nanawan.', 'Me duele la cabeza.'),
            row(2, 'Umay anchata nanawan.', 'Me duele mucho la cabeza.'),
            row(3, "Q'ichaliywan kachkani.", 'Tengo diarrea.'),
            row(4, 'Allin p\'unchay.', 'Buenos días.'),
            row(5, 'Maypitaq laboratorio kachkan?', '¿Dónde está el laboratorio?'),
            row(6, 'Hampiy tukukapun.', 'Se me terminó el medicamento.')]


def test_clean_duplicates_and_reject_contradictions():
    rows = examples()
    cleaned = clean_rows(rows + [dict(rows[0], id='duplicate', source_text='  Umay nanawan.  ')])
    assert len(cleaned) == len(rows)
    with pytest.raises(ValueError, match='Conflicting'):
        clean_rows(rows + [dict(rows[0], id='different', source_text='UMAY NANAWAN', target_text='Tengo diarrea.')])
    with pytest.raises(ValueError, match='IDs'):
        clean_rows(rows + [dict(rows[2], id='1')])


def test_disjoint_families_and_stable_split_independent_of_input_order():
    prepared = prepare_dataset(examples())
    assert prepared['summary']['cleaned'] == 6
    assert prepared['summary']['groups'] >= 3
    splits = prepared['splits']
    all_ids = [r['id'] for split in splits.values() for r in split]
    assert sorted(all_ids) == ['1', '2', '3', '4', '5', '6']
    assert all(splits[name] for name in ('train', 'validation', 'test'))
    assert next(name for name, rows in splits.items() if any(r['id'] == '1' for r in rows)) == next(name for name, rows in splits.items() if any(r['id'] == '2' for r in rows))
    assert splits == prepare_dataset(list(reversed(examples())))['splits']
    for name, rows in splits.items():
        assert prepared['summary'][name] == len(rows)


def test_too_few_families_cannot_fake_heldout_evaluation():
    with pytest.raises(ValueError, match='three distinct'):
        prepare_dataset(examples()[:2])
