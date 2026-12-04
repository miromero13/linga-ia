"""Validation chooses checkpoints; test only compares the locked winner to base."""
from copy import deepcopy

import pytest

from app.ai.translation.training_evaluation import CheckpointSelector, evaluate_split, activation_decision


def metric(score, total=1):
    return dict(chrf=score, exact_match=0.0, matched=0, total=total, examples=[])


def report():
    return dict(version=2, selected_epoch=5, selection_metric='validation_chrf', test_used_for_selection=False,
                dataset=dict(train=3, validation=1, test=1),
                split_ids=dict(train=['a', 'b', 'c'], validation=['v'], test=['t']),
                baseline=dict(validation=metric(20), test=metric(30)),
                candidate=dict(validation=metric(40), test=metric(50)))


def test_best_epoch_uses_validation_not_latest_epoch_or_train_loss():
    selector = CheckpointSelector()
    assert selector.consider(1, metric(20))
    assert selector.consider(5, metric(40))
    assert not selector.consider(10, metric(30))
    assert selector.best_epoch == 5
    assert selector.best_metrics['chrf'] == 40


def test_generated_evaluation_and_activation_report():
    rows = [dict(id='v', source_language='quy', source_text='Umay nanawan.', target_text='Me duele la cabeza.')]
    calls = []
    def translate(text, language):
        calls.append((text, language))
        return 'Me duele la cabeza.'
    evaluated = evaluate_split(rows, translate)
    assert evaluated['matched'] == evaluated['total'] == 1
    assert evaluated['exact_match'] == 1.0
    assert evaluated['chrf'] == 100
    assert calls == [('Umay nanawan.', 'quy')]
    assert evaluated['examples'][0]['source_text'] == 'Umay nanawan.'
    assert activation_decision(report())[0] is True
    for field, score in [('validation', 19), ('test', 30), ('test', 29)]:
        value = deepcopy(report())
        value['candidate'][field]['chrf'] = score
        accepted, reason = activation_decision(value)
        assert not accepted and reason


def test_missing_or_leaky_evaluation_cannot_activate():
    for value in [{}, dict(report(), test_used_for_selection=True), dict(report(), split_ids=dict(train=['a'], validation=['a'], test=['t']))]:
        with pytest.raises(ValueError):
            activation_decision(value)
