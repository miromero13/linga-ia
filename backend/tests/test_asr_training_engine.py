"""Actual offline Whisper optimization and subprocess, no model download.

Synthetic waveforms verify mechanics, not accuracy on real human speech.
"""
import hashlib
import io
import json
import tempfile
import time
import wave
from functools import wraps
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.ai.asr.training import train_dataset
from app.ai.asr.training_dataset import decode_wav
from app.ai.asr.training_metrics import activation_decision
from app.ai.asr.training_store import atomic_json
from app.core.dependencies import get_current_user
from app.modules.asr_training import router as routes


def tiny_base(directory):
    torch = pytest.importorskip('torch')
    transformers = pytest.importorskip('transformers')
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
    directory.mkdir(parents=True)
    special = ['<|endoftext|>', '<|startoftranscript|>', '<|notimestamps|>']
    raw = Tokenizer(models.BPE(unk_token=special[0]))
    raw.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    raw.decoder = decoders.ByteLevel()
    raw.train_from_iterator(['Umay nanawan. Me duele la cabeza.'], trainers.BpeTrainer(vocab_size=100, special_tokens=special))
    raw.save(str(directory / 'tokenizer.json'))
    tokenizer = transformers.WhisperTokenizerFast(tokenizer_file=str(directory / 'tokenizer.json'),
        unk_token=special[0], bos_token=special[0], eos_token=special[0], pad_token=special[0],
        language=None, task=None, predict_timestamps=False)
    extractor = transformers.WhisperFeatureExtractor(feature_size=80, sampling_rate=16000, hop_length=160, chunk_length=1, n_fft=400)
    processor = transformers.WhisperProcessor(feature_extractor=extractor, tokenizer=tokenizer)
    processor.save_pretrained(directory)
    torch.manual_seed(7)
    config = transformers.WhisperConfig(vocab_size=len(tokenizer), num_mel_bins=80, d_model=16,
        encoder_layers=1, decoder_layers=1, encoder_attention_heads=2, decoder_attention_heads=2,
        encoder_ffn_dim=32, decoder_ffn_dim=32, max_source_positions=50, max_target_positions=64,
        decoder_start_token_id=tokenizer.convert_tokens_to_ids(special[1]), pad_token_id=tokenizer.pad_token_id,
        bos_token_id=tokenizer.bos_token_id, eos_token_id=tokenizer.eos_token_id,
        suppress_tokens=[], begin_suppress_tokens=[])
    model = transformers.WhisperForConditionalGeneration(config)
    model.generation_config.forced_decoder_ids = None
    model.generation_config.is_multilingual = False
    model.generation_config.no_timestamps_token_id = tokenizer.convert_tokens_to_ids(special[2])
    model.save_pretrained(directory)
    return torch, transformers, processor


def wav_bytes(frequency):
    import numpy as np
    samples = (np.sin(2 * np.pi * frequency * np.arange(5000) / 16000) * 10000).astype('<i2')
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(16000)
        file.writeframes(samples.tobytes())
    return buffer.getvalue()


def prepared_dataset(directory):
    directory.mkdir(parents=True)
    recordings = []
    for index, frequency in enumerate([440, 550, 660]):
        wav = wav_bytes(frequency)
        name = f'{index}.wav'
        (directory / name).write_bytes(wav)
        recordings.append(dict(id=f'A{index}', audio_path=name, texto_quechua='Umay nanawan.', speaker_id='speaker_01', pcm_sha256=hashlib.sha256(decode_wav(wav)).hexdigest()))
    return dict(id='a' * 32, ready=True, rows=recordings, recordings=recordings,
                splits=dict(train=['A0'], validation=['A1'], test=['A2']),
                summary=dict(recordings=3, seconds=0.9375, speakers=1, split_mode='recording_disjoint_known_speakers', train=1, validation=1, test=1))


def test_actual_whisper_weights_change_from_fresh_base_and_only_train_audio_enters_backward(tmp_path, monkeypatch):
    base = tmp_path / 'base'
    torch, transformers, processor = tiny_base(base)
    monkeypatch.setenv('ASR_TRAINING_MODEL_ID', str(base))
    monkeypatch.setenv('ASR_TRAINING_DEVICE', 'cpu')
    directory = tmp_path / 'dataset'
    dataset = prepared_dataset(directory)
    loaded, trained_features = [], []

    def factory(path):
        loaded.append(path)
        model = transformers.WhisperForConditionalGeneration.from_pretrained(path)
        original_forward = model.forward
        @wraps(original_forward)
        def forward(*args, **kwargs):
            if model.training and kwargs.get('labels') is not None:
                trained_features.append(kwargs['input_features'].detach().cpu().clone())
            return original_forward(*args, **kwargs)
        model.forward = forward
        return model

    first, second = tmp_path / 'first', tmp_path / 'second'
    train_dataset(dataset, directory, first, epochs=1, model_factory=factory)
    train_dataset(dataset, directory, second, epochs=1, model_factory=factory)
    assert loaded == [str(base), str(first), str(base), str(base), str(second), str(base)]
    from app.ai.asr.trained import WhisperRuntime
    runtime = WhisperRuntime(str(base))
    expected = runtime.features(decode_wav((directory / '0.wav').read_bytes()))
    assert trained_features and all(torch.equal(value, expected) for value in trained_features)
    before = transformers.WhisperForConditionalGeneration.from_pretrained(base).state_dict()
    after = transformers.WhisperForConditionalGeneration.from_pretrained(first).state_dict()
    again = transformers.WhisperForConditionalGeneration.from_pretrained(second).state_dict()
    assert any(not torch.equal(before[key], after[key]) for key in before)
    assert all(torch.equal(after[key], again[key]) for key in after)
    report = json.loads((first / 'evaluation.json').read_text())
    assert report['selected_epoch'] == 1
    assert report['candidate']['test']['total'] == report['baseline']['test']['total'] == 1
    assert isinstance(activation_decision(report, dataset)[0], bool)


def test_real_asr_subprocess_reports_metrics_and_tests_wav(monkeypatch):
    import zipfile
    backend = Path(__file__).resolve().parents[1]
    (backend / 'data').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='asr-smoke-', dir=backend / 'data') as folder:
        root = Path(folder)
        tiny_base(root / 'base')
        monkeypatch.setenv('ASR_TRAINING_MODEL_ID', str(root / 'base'))
        monkeypatch.setenv('ASR_TRAINING_DEVICE', 'cpu')
        monkeypatch.setenv('ASR_TRAINING_EPOCHS', '1')
        monkeypatch.setenv('ASR_TRAINING_ROOT', str(root))
        app = FastAPI()
        app.include_router(routes.router)
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(roles=[SimpleNamespace(name='Administrator')])
        manifest = [dict(id=f'A{i}', audio_path=f'{i}.wav', texto_quechua='Umay nanawan.', speaker_id='speaker_01') for i in range(3)]
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            for i, frequency in enumerate([440, 550, 660]):
                archive.writestr(f'{i}.wav', wav_bytes(frequency))
        with TestClient(app) as client:
            response = client.post('/asr-training/datasets', json=dict(rows=manifest))
            assert response.status_code == 201, response.text
            identifier = response.json()['id']
            response = client.put(f'/asr-training/datasets/{identifier}/audio', content=buffer.getvalue(), headers={'Content-Type': 'application/zip'})
            assert response.status_code == 200, response.text
            response = client.post('/asr-training/jobs', json=dict(dataset_id=identifier))
            assert response.status_code == 202, response.text
            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                response = client.get('/asr-training')
                assert response.status_code == 200, response.text
                status = response.json()
                if status['job']['status'] in ('completed', 'failed'):
                    break
                time.sleep(0.05)
            else:
                pytest.fail('ASR worker exceeded 40-second smoke limit')
            assert status['job']['status'] == 'completed', status
            assert status['job']['evaluation']['candidate']['test']['total'] == 1
            assert status['job']['evaluation']['baseline']['test']['total'] == 1
            assert status['job']['progress'] == 100
            from app.ai.asr import trained
            monkeypatch.setattr(trained, '_test_runtime', None)
            monkeypatch.setattr(trained, '_test_key', None)
            response = client.post('/asr-training/test', content=wav_bytes(440), headers={'Content-Type': 'audio/wav'})
            assert response.status_code == 200, response.text
            assert isinstance(response.json()['text'], str)
            assert response.json()['trained'] is bool(status['active_model'])
