"""Short-recording Whisper inference shared by training, admin and active ASR."""
from __future__ import annotations

import copy
import os
from threading import Lock
from typing import Callable

from .training_store import active_record
from .whisper import DEFAULT_MODEL_IDS


def base_model_id() -> str:
    return os.getenv('ASR_TRAINING_MODEL_ID', DEFAULT_MODEL_IDS['quy']).strip()


def runtime_device() -> str:
    return os.getenv('ASR_TRAINING_DEVICE', 'cpu').strip()


class WhisperRuntime:
    """Use the checkpoint tokenizer's decoder prefix, never language='quy'."""
    def __init__(self, model_id: str, device='cpu', *, processor_factory=None, model_factory=None):
        from transformers import WhisperForConditionalGeneration, WhisperProcessor
        self.processor = (processor_factory or WhisperProcessor.from_pretrained)(model_id)
        self.model = (model_factory or WhisperForConditionalGeneration.from_pretrained)(model_id)
        self.model.to(device)
        self.model.eval()
        self.model_id = model_id
        self.device = device

    def features(self, pcm: bytes):
        import numpy as np
        if not pcm or len(pcm) % 2 or len(pcm) > 30 * 32000:
            raise ValueError('Audio must be complete mono PCM16 samples up to 30 seconds.')
        waveform = np.frombuffer(pcm, dtype='<i2').astype('float32') / 32768.0
        return self.processor.feature_extractor(waveform, sampling_rate=16000, return_tensors='pt').input_features

    def transcribe_pcm(self, pcm: bytes) -> str:
        import torch
        from transformers.generation.utils import GenerationMixin
        features = self.features(pcm).to(self.device)
        prefix = list(self.processor.tokenizer.prefix_tokens)
        if not prefix or prefix[0] != self.model.config.decoder_start_token_id:
            raise RuntimeError('Whisper model and tokenizer decoder prefixes are incompatible.')
        config = copy.deepcopy(self.model.generation_config)
        config.forced_decoder_ids = None
        config.forced_bos_token_id = None
        decoder_ids = torch.tensor([prefix], dtype=torch.long, device=self.device)
        limit = min(128, self.model.config.max_target_positions - len(prefix))
        if limit < 1:
            raise RuntimeError('Whisper decoder context is too small.')
        # These are <=30-second recordings. Generic encoder-decoder generation
        # with an explicit transcript prefix avoids unsupported Quechua language
        # detection/timestamps/translation, while using genuine Whisper weights.
        with torch.inference_mode():
            output = GenerationMixin.generate(
                self.model, input_features=features, decoder_input_ids=decoder_ids,
                generation_config=config, max_new_tokens=limit, num_beams=1,
                do_sample=False, use_cache=True,
            )
        return self.processor.batch_decode(output, skip_special_tokens=True)[0].strip()


_test_lock = Lock()
_test_runtime = None
_test_key = None


def transcribe_for_admin(pcm: bytes) -> dict:
    global _test_runtime, _test_key
    with _test_lock:
        active = active_record()
        key = (active['id'], active['model_path']) if active else ('base', base_model_id())
        if _test_runtime is None or _test_key != key:
            candidate = WhisperRuntime(key[1], runtime_device())
            _test_runtime, _test_key = candidate, key
        return dict(text=_test_runtime.transcribe_pcm(pcm), model_id=key[0] if active else key[1], trained=bool(active))


class SwitchingASRAdapter:
    """Refresh is controlled by LiveASRCoordinator between active captures."""
    def __init__(self, fallback_factory: Callable):
        self._fallback_factory = fallback_factory
        self._fallback = None
        self._selection = None
        self._runtime = None
        self.refresh()

    def refresh(self) -> bool:
        record = active_record()
        selection = (record['id'], record['model_path']) if record else None
        if selection == self._selection:
            return False
        self._selection, self._runtime = selection, None
        return True

    def _base(self):
        if self._fallback is None:
            self._fallback = self._fallback_factory()
        return self._fallback

    def _whisper(self):
        if self._runtime is None:
            self._runtime = WhisperRuntime(self._selection[1], runtime_device())
        return self._runtime

    def load_languages(self, language_codes):
        for language in language_codes:
            if language == 'quy' and self._selection:
                self._whisper()
            else:
                self._base().load_languages([language])

    def transcribe_pcm(self, pcm_data, language_code, sample_rate_hz=16000, channels=1):
        if sample_rate_hz != 16000 or channels != 1 or isinstance(sample_rate_hz, bool) or isinstance(channels, bool):
            raise ValueError('ASR requires mono PCM16 at 16000 Hz.')
        if language_code == 'quy' and self._selection:
            return self._whisper().transcribe_pcm(bytes(pcm_data))
        return self._base().transcribe_pcm(pcm_data, language_code, sample_rate_hz=sample_rate_hz, channels=channels)
