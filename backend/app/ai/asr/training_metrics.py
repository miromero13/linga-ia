"""Corpus WER/CER and short-recording file integrity for ASR training."""
import hashlib
import math

from .metrics import compute_error_metrics
from .training_dataset import DatasetValidationError, decode_wav, validate_archive_path


def load_pcm(directory, row):
    relative = validate_archive_path(row['audio_path'])
    path = (directory / relative).resolve()
    if not path.is_relative_to(directory.resolve()) or not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise DatasetValidationError('Recording is unavailable or outside the validated dataset.')
    pcm = decode_wav(path.read_bytes())
    if hashlib.sha256(pcm).hexdigest() != row['pcm_sha256']:
        raise DatasetValidationError('Recording changed after validation. Upload a new dataset.')
    return pcm


def evaluate_recordings(rows, directory, runtime):
    word_errors = word_count = char_errors = char_count = 0
    examples = []
    for row in rows:
        text = runtime.transcribe_pcm(load_pcm(directory, row))
        metrics = compute_error_metrics(row['texto_quechua'], text)
        if not metrics.reference_word_count or not metrics.reference_character_count:
            raise DatasetValidationError('Transcription must contain words.')
        word_errors += metrics.word_edit_distance
        word_count += metrics.reference_word_count
        char_errors += metrics.character_edit_distance
        char_count += metrics.reference_character_count
        examples.append(dict(id=row['id'], reference=row['texto_quechua'], text=text,
                             wer=metrics.wer, cer=metrics.cer))
    if not rows:
        raise DatasetValidationError('ASR evaluation requires nonempty held-out recordings.')
    examples.sort(key=lambda example: (-example['wer'], example['id']))
    return dict(wer=word_errors / word_count, cer=char_errors / char_count, total=len(rows),
                word_errors=word_errors, word_count=word_count,
                character_errors=char_errors, character_count=char_count, examples=examples[:5])


def metric_key(metric):
    return metric['wer'], metric['cer']


def activation_decision(report, dataset):
    try:
        if report['version'] != 1 or report['phase'] != 'completed' or report['selected_epoch'] < 1:
            raise ValueError('Incomplete ASR evaluation.')
        if report['split_ids'] != dataset['splits'] or report['dataset'] != dataset['summary']:
            raise ValueError('ASR evaluation partitions do not match the validated dataset.')
        ids = [item for values in report['split_ids'].values() for item in values]
        if len(ids) != len(set(ids)):
            raise ValueError('ASR evaluation partitions overlap.')
        for model in ('baseline', 'candidate'):
            for split in ('validation', 'test'):
                value = report[model][split]
                if value['total'] != len(dataset['splits'][split]) or value['total'] < 1:
                    raise ValueError('Invalid ASR evaluation count.')
                if any(not math.isfinite(value[key]) or value[key] < 0 for key in ('wer', 'cer')):
                    raise ValueError('Invalid ASR evaluation metrics.')
        if metric_key(report['candidate']['validation']) > metric_key(report['baseline']['validation']):
            return False, 'Validation error increased; the previous model was preserved.'
        if metric_key(report['candidate']['test']) >= metric_key(report['baseline']['test']):
            return False, 'No held-out WER/CER improvement over Whisper base; the previous model was preserved.'
        return True, 'Held-out WER/CER improved without validation regression.'
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError('Missing ASR evaluation proof.') from exc
