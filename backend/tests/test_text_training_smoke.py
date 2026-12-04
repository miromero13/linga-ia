"""Offline real PyTorch optimization, checkpoint reload and API worker smoke.

No network, downloaded model or database. A tiny NLLB-compatible M2M100
model proves orchestration/weight updates, not Quechua translation quality.
"""
import json
import tempfile
from functools import wraps
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.ai.translation.training import train
from app.ai.translation.training_store import active_checkpoint
from app.core.config import settings
from app.core.dependencies import get_current_user
from app.modules.translations import training_router as routes
from app.ai.translation.training_dataset import prepare_dataset
from training_examples import ROWS


def tiny_base(path):
    torch = pytest.importorskip('torch')
    transformers = pytest.importorskip('transformers')
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace

    torch.set_num_threads(1)
    torch.manual_seed(4)
    vocabulary = ['<s>', '<pad>', '</s>', '<unk>', 'quy_Latn', 'spa_Latn']
    for row in ROWS:
        for text in (row['source_text'], row['target_text']):
            for token, _ in Whitespace().pre_tokenize_str(text):
                if token not in vocabulary:
                    vocabulary.append(token)
    vocab = {word: index for index, word in enumerate(vocabulary)}
    raw = Tokenizer(WordLevel(vocab, unk_token='<unk>'))
    raw.pre_tokenizer = Whitespace()
    tokenizer = transformers.NllbTokenizerFast(tokenizer_object=raw, bos_token='<s>', eos_token='</s>', pad_token='<pad>', unk_token='<unk>', src_lang='quy_Latn', tgt_lang='spa_Latn')
    tokenizer.save_pretrained(path)
    config = transformers.M2M100Config(vocab_size=len(tokenizer), d_model=16, encoder_layers=1, decoder_layers=1, encoder_attention_heads=2, decoder_attention_heads=2, encoder_ffn_dim=32, decoder_ffn_dim=32, max_position_embeddings=256, pad_token_id=tokenizer.pad_token_id, eos_token_id=tokenizer.eos_token_id, bos_token_id=tokenizer.bos_token_id, decoder_start_token_id=tokenizer.eos_token_id)
    model = transformers.M2M100ForConditionalGeneration(config)
    # Build a tiny PRETRAINED base that actually generates the fixture phrase.
    # This lets subprocess smoke test the strict fit gate without downloading
    # weights; optimization still changes its weights on each independent run.
    from app.ai.translation.service import NLLBTranslator
    from app.ai.translation.training_quality import normalized_translation
    batch = tokenizer(ROW['source_text'], text_target=ROW['target_text'], return_tensors='pt')
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)
    for step in range(200):
        model.train()
        optimizer.zero_grad()
        loss = model(**batch).loss
        loss.backward()
        optimizer.step()
        if (step + 1) % 20 == 0:
            model.eval()
            provider = NLLBTranslator(model_id=str(path), tokenizer_factory=lambda _: tokenizer, model_factory=lambda _: model)
            if normalized_translation(provider.translate(ROW['source_text'], 'quy')) == normalized_translation(ROW['target_text']):
                break
    else:
        pytest.fail('Tiny pretrained fixture did not learn its example')
    model.save_pretrained(path)
    return torch, transformers


ROW = dict(id='Q1', source_language='quy', source_text='Umay nanawan.', target_language='es', target_text='Me duele la cabeza.')


def test_real_training_changes_weights_and_always_reloads_base(tmp_path, monkeypatch):
    base = tmp_path / 'base'
    torch, transformers = tiny_base(base)
    original = settings.translation_model_id
    device = settings.translation_device
    object.__setattr__(settings, 'translation_model_id', str(base))
    object.__setattr__(settings, 'translation_device', 'cpu')
    loaded, observed_labels = [], []

    def factory(model_id):
        loaded.append(model_id)
        model = transformers.AutoModelForSeq2SeqLM.from_pretrained(model_id)
        original_forward = model.forward
        @wraps(original_forward)
        def forward(*args, **kwargs):
            if model.training and kwargs.get('labels') is not None:
                observed_labels.append(kwargs['labels'].detach().cpu().tolist())
            return original_forward(*args, **kwargs)
        model.forward = forward
        return model

    try:
        first, second = tmp_path / 'first', tmp_path / 'second'
        progress = []
        loss = train(ROWS, first, model_factory=factory, epochs=1, progress=lambda *values: progress.append(values))
        train(ROWS, second, model_factory=factory, epochs=1)
        assert loaded == [str(base), str(first), str(base), str(base), str(second), str(base)]
        split = prepare_dataset(ROWS)['splits']
        tokenizer = transformers.AutoTokenizer.from_pretrained(base)
        tokenizer.src_lang, tokenizer.tgt_lang = 'quy_Latn', 'spa_Latn'
        train_labels = tokenizer(text_target=split['train'][0]['target_text'], return_tensors='pt')['input_ids'].tolist()
        assert observed_labels and all(labels == train_labels for labels in observed_labels)
        evaluation = json.loads((first / 'training-evaluation.json').read_text())
        assert evaluation['selected_epoch'] == 1
        assert evaluation['test_used_for_selection'] is False
        assert loss > 0 and progress[-1][1] == 1
        before = transformers.AutoModelForSeq2SeqLM.from_pretrained(base).state_dict()
        after = transformers.AutoModelForSeq2SeqLM.from_pretrained(first).state_dict()
        again = transformers.AutoModelForSeq2SeqLM.from_pretrained(second).state_dict()
        assert any(not torch.equal(before[key], after[key]) for key in before)
        assert all(torch.equal(after[key], again[key]) for key in after)
        assert torch.equal(before['model.shared.weight'], after['model.shared.weight'])
        assert any(not torch.equal(before[key], after[key]) for key in before if key.startswith('model.encoder.'))
    finally:
        object.__setattr__(settings, 'translation_model_id', original)
        object.__setattr__(settings, 'translation_device', device)


def test_real_subprocess_text_only_api_evaluates_before_activation(monkeypatch):
    backend = Path(__file__).resolve().parents[1]
    parent = backend / 'data'
    parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='training-smoke-', dir=parent) as folder:
        root = Path(folder)
        base = root / 'base'
        tiny_base(base)
        monkeypatch.setenv('TRANSLATION_MODEL_ID', str(base))
        monkeypatch.setenv('TRANSLATION_DEVICE', 'cpu')
        monkeypatch.setenv('TRANSLATION_TRAINING_ROOT', str(root))
        original, device = settings.translation_model_id, settings.translation_device
        object.__setattr__(settings, 'translation_model_id', str(base))
        object.__setattr__(settings, 'translation_device', 'cpu')
        app = FastAPI()
        app.include_router(routes.router)
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(roles=[SimpleNamespace(name='Administrator')])
        try:
            with TestClient(app) as client:
                first_id = None
                for index in range(2):
                    response = client.post('/translations/training', json={'rows': ROWS})
                    assert response.status_code == 202, response.text
                    job = response.json()
                    deadline = time.monotonic() + 45
                    while time.monotonic() < deadline:
                        status_response = client.get('/translations/training')
                        assert status_response.status_code == 200
                        status = status_response.json()
                        if status['job']['status'] in ('completed', 'failed'):
                            break
                        time.sleep(0.05)
                    else:
                        pytest.fail('Training subprocess exceeded 45 seconds')
                    assert status['job']['status'] == 'completed', status
                    assert status['job']['progress'] == 100
                    assert status['job']['loss'] > 0
                    evaluation = status['job']['evaluation']
                    assert evaluation['candidate']['test']['total'] == evaluation['baseline']['test']['total'] == 1
                    assert evaluation['test_used_for_selection'] is False
                    assert evaluation['dataset']['train'] == evaluation['dataset']['validation'] == evaluation['dataset']['test'] == 1
                    if status['job']['activated']:
                        assert status['active_model']['id'] == job['id']
                        assert active_checkpoint(root)[0] == job['id']
                    else:
                        assert 'preserved' in status['job']['activation_reason']
                    if first_id:
                        assert job['id'] != first_id
                        assert (root / 'models' / first_id).is_dir()
                    first_id = job['id']
                from app.ai.translation.service import NLLBTranslator
                candidate = NLLBTranslator(model_id=str(root / 'models' / first_id))
                translated = candidate.translate(ROW['source_text'], 'quy')
                assert isinstance(translated, str)
        finally:
            object.__setattr__(settings, 'translation_model_id', original)
            object.__setattr__(settings, 'translation_device', device)
