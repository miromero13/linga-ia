"""Isolated public-contract fixtures; no production dataset or model history."""
from app.ai.translation.training_dataset import prepare_dataset

ROWS = [
    dict(id='Q1', source_language='quy', source_text='Umay nanawan.', target_language='es', target_text='Me duele la cabeza.'),
    dict(id='Q2', source_language='quy', source_text="Allin p'unchay.", target_language='es', target_text='Buenos días.'),
    dict(id='Q3', source_language='quy', source_text='Maypitaq laboratorio kachkan?', target_language='es', target_text='¿Dónde está el laboratorio?'),
]


def evaluation_report(rows, candidate_score=40, base_score=20):
    prepared = prepare_dataset(rows)
    def metric(score, split):
        return dict(chrf=score, exact_match=0.0, matched=0, total=len(prepared['splits'][split]), examples=[])
    return dict(version=2, dataset=prepared['summary'], split_ids={name: [r['id'] for r in values] for name, values in prepared['splits'].items()},
                grouping_rule=prepared['rule'], selection_metric='validation_chrf', selected_epoch=2,
                test_used_for_selection=False, phase='completed',
                baseline={split: metric(base_score, split) for split in ('validation', 'test')},
                candidate={split: metric(candidate_score, split) for split in ('validation', 'test')},
                activation=None)
