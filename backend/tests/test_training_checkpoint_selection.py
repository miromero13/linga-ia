"""Real weights must be restored from the validation winner, not final epoch."""
import json

from app.ai.translation import training
from app.ai.translation.training_dataset import prepare_dataset
from app.core.config import settings
from test_text_training_smoke import tiny_base
from training_examples import ROWS


def test_restores_validation_winner_and_never_selects_using_test(tmp_path, monkeypatch):
    base = tmp_path / 'base'
    torch, transformers = tiny_base(base)
    old_model, old_device = settings.translation_model_id, settings.translation_device
    object.__setattr__(settings, 'translation_model_id', str(base))
    object.__setattr__(settings, 'translation_device', 'cpu')
    prepared = prepare_dataset(ROWS)['splits']
    calls = []
    scores = []

    def scripted(rows, translate):
        ids = [row['id'] for row in rows]
        calls.append(ids)
        return dict(chrf=scores.pop(0), exact_match=0.0, matched=0, total=len(rows), examples=[])

    monkeypatch.setattr(training, 'evaluate_split', scripted)
    try:
        # Same first epoch and seed, used as a reference weight snapshot.
        scores[:] = [20, 70, 70, 60, 30]
        training.train(ROWS, tmp_path / 'epoch-one', epochs=1)
        calls.clear()
        # Validation gets WORSE at epoch5. After reload the winner scores70.
        # The test scores60/30 are not seen until selection/restoration finish.
        scores[:] = [20, 70, 50, 70, 60, 30]
        training.train(ROWS, tmp_path / 'selected', epochs=5)
        report = json.loads((tmp_path / 'selected/training-evaluation.json').read_text())
        assert report['selected_epoch'] == 1
        val_ids = [row['id'] for row in prepared['validation']]
        test_ids = [row['id'] for row in prepared['test']]
        assert calls == [val_ids, val_ids, val_ids, val_ids, test_ids, test_ids]
        first = transformers.AutoModelForSeq2SeqLM.from_pretrained(tmp_path / 'epoch-one').state_dict()
        selected = transformers.AutoModelForSeq2SeqLM.from_pretrained(tmp_path / 'selected').state_dict()
        assert all(torch.equal(first[name], selected[name]) for name in first)
        assert scores == []
    finally:
        object.__setattr__(settings, 'translation_model_id', old_model)
        object.__setattr__(settings, 'translation_device', old_device)
