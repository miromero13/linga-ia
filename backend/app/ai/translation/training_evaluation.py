"""Held-out generated metrics and explicit checkpoint/activation policy."""
import math
from copy import deepcopy

from .metrics import compute_chrf_plus_plus
from .training_quality import normalized_translation


def evaluate_split(rows, translate):
    scores, examples, matched = [], [], 0
    for row in rows:
        generated = translate(row['source_text'], row['source_language'])
        score = compute_chrf_plus_plus(row['target_text'], generated)
        scores.append(score)
        matched += normalized_translation(generated) == normalized_translation(row['target_text'])
        examples.append(dict(id=row['id'], source_text=row['source_text'], expected=row['target_text'], generated=generated, chrf=score))
    if not scores:
        raise ValueError('Evaluation requires held-out examples.')
    examples.sort(key=lambda item: (item['chrf'], item['id']))
    return dict(chrf=round(sum(scores) / len(scores), 6), exact_match=matched / len(scores),
                matched=matched, total=len(scores), examples=examples[:5])


class CheckpointSelector:
    """No test score or train loss is accepted by this selection interface."""
    def __init__(self):
        self.best_epoch = None
        self.best_metrics = None

    def consider(self, epoch, validation):
        key = validation['chrf'], validation['exact_match']
        previous = (self.best_metrics['chrf'], self.best_metrics['exact_match']) if self.best_metrics else None
        if previous is None or key > previous:
            self.best_epoch, self.best_metrics = epoch, deepcopy(validation)
            return True
        return False


def activation_decision(report):
    """Reject incomplete/leaky proof; keep old model if improvement is absent."""
    try:
        if report['version'] != 2 or report['selection_metric'] != 'validation_chrf' or report['test_used_for_selection'] is not False:
            raise ValueError('Invalid evaluation protocol.')
        if not isinstance(report['selected_epoch'], int) or report['selected_epoch'] < 1:
            raise ValueError('Missing selected checkpoint.')
        ids = report['split_ids']
        all_ids = [item for split in ('train', 'validation', 'test') for item in ids[split]]
        if len(all_ids) != len(set(all_ids)):
            raise ValueError('Evaluation split overlap.')
        for split in ('train', 'validation', 'test'):
            if not ids[split] or len(ids[split]) != report['dataset'][split]:
                raise ValueError('Invalid partition counts.')
        for model in ('baseline', 'candidate'):
            for split in ('validation', 'test'):
                metric = report[model][split]
                if metric['total'] != report['dataset'][split] or not math.isfinite(metric['chrf']) or not 0 <= metric['chrf'] <= 100:
                    raise ValueError('Invalid held-out metrics.')
        if report['candidate']['validation']['chrf'] + 1e-6 < report['baseline']['validation']['chrf']:
            return False, 'The selected model regressed on validation; the previous active model was preserved.'
        if report['candidate']['test']['chrf'] <= report['baseline']['test']['chrf'] + 1e-6:
            return False, 'No held-out test improvement over NLLB base; the previous active model was preserved.'
        return True, 'The selected model improved held-out test chrF++ without validation regression.'
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError('Missing or invalid held-out evaluation proof.') from exc
