"""Real fresh-base Whisper adaptation for a single-speaker short-audio demo."""
import os

from .trained import WhisperRuntime, base_model_id, runtime_device
from .training_metrics import activation_decision, evaluate_recordings, load_pcm, metric_key
from .training_store import atomic_json


def train_dataset(dataset, directory, output, *, epochs=None, progress=None, processor_factory=None, model_factory=None):
    import torch
    import numpy as np

    epochs = epochs if epochs is not None else int(os.getenv('ASR_TRAINING_EPOCHS', '5'))
    if not 1 <= epochs <= 30:
        raise ValueError('ASR epochs must be between 1 and 30.')
    torch.set_num_threads(min(4, torch.get_num_threads()))
    torch.manual_seed(42)
    np.random.seed(42)  # Whisper SpecAugment also draws from NumPy.
    rows = {row['id']: row for row in dataset['recordings']}
    splits = {name: [rows[identifier] for identifier in ids] for name, ids in dataset['splits'].items()}
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    report = dict(version=1, dataset=dataset['summary'], split_ids=dataset['splits'], selected_epoch=None,
                  phase='baseline_validation', baseline=dict(validation=None, test=None),
                  candidate=dict(validation=None, test=None), activation=None)
    loss_value, current_epoch = None, 0

    def publish(phase, percent):
        report['phase'] = phase
        atomic_json(output / 'evaluation.json', report)
        if progress:
            progress(percent, current_epoch, loss_value)

    publish('baseline_validation', 0)
    runtime = WhisperRuntime(base_model_id(), runtime_device(), processor_factory=processor_factory, model_factory=model_factory)
    model, processor = runtime.model, runtime.processor
    report['baseline']['validation'] = evaluate_recordings(splits['validation'], directory, runtime)
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    for stack in (model.model.encoder, model.model.decoder):
        if not stack.layers:
            raise RuntimeError('Whisper model has no trainable encoder/decoder blocks.')
        for layer in stack.layers[-2:]:
            for parameter in layer.parameters():
                parameter.requires_grad_(True)
        norm = getattr(stack, 'layer_norm', None)
        if norm is not None:
            for parameter in norm.parameters():
                parameter.requires_grad_(True)
    trainable = {name: parameter for name, parameter in model.named_parameters() if parameter.requires_grad}
    optimizer = torch.optim.AdamW(list(trainable.values()), lr=1e-4)
    examples = []
    for row in splits['train']:
        labels = processor.tokenizer(row['texto_quechua'], return_tensors='pt').input_ids
        if labels.shape[-1] and labels[0, 0].item() == model.config.decoder_start_token_id:
            labels = labels[:, 1:]
        if not labels.shape[-1] or labels.shape[-1] > model.config.max_target_positions:
            raise ValueError('A transcription exceeds the Whisper decoder context. Use shorter recordings.')
        examples.append((row, labels))
    best_weights, best_metrics, best_epoch, stale = None, None, None, 0
    for epoch in range(epochs):
        current_epoch = epoch + 1
        model.train()
        for position, index in enumerate(torch.randperm(len(examples)).tolist()):
            row, labels = examples[index]
            features = runtime.features(load_pcm(directory, row)).to(runtime.device)
            optimizer.zero_grad(set_to_none=True)
            loss = model(input_features=features, labels=labels.to(runtime.device), use_cache=False).loss
            if not torch.isfinite(loss):
                raise RuntimeError('Whisper training produced non-finite loss.')
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(trainable.values()), 1.0)
            optimizer.step()
            loss_value = float(loss.detach().cpu())
            publish('training', min(85, int((epoch + (position + 1) / len(examples)) * 85 / epochs)))
        model.eval()
        publish('validation', min(85, int(current_epoch * 85 / epochs)))
        validation = evaluate_recordings(splits['validation'], directory, runtime)
        if best_metrics is None or metric_key(validation) < metric_key(best_metrics):
            best_metrics, best_epoch = validation, current_epoch
            best_weights = {name: parameter.detach().cpu().clone() for name, parameter in trainable.items()}
            stale = 0
        else:
            stale += 1
        report['candidate']['validation'] = best_metrics
        report['selected_epoch'] = best_epoch
        publish('validation', min(85, int(current_epoch * 85 / epochs)))
        if stale >= 3:
            break
    with torch.no_grad():
        for name, parameter in trainable.items():
            parameter.copy_(best_weights[name].to(parameter.device))
    model.eval()
    publish('saving', 90)
    model.save_pretrained(output)
    processor.save_pretrained(output)
    del runtime, model, processor, optimizer, trainable, best_weights, stack, layer, norm, parameter, loss, features
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    verified = WhisperRuntime(str(output), runtime_device(), processor_factory=processor_factory, model_factory=model_factory)
    validation = evaluate_recordings(splits['validation'], directory, verified)
    if metric_key(validation) != metric_key(best_metrics):
        raise RuntimeError('Reloaded Whisper checkpoint does not reproduce validation metrics.')
    report['candidate']['validation'] = validation
    publish('final_test', 94)
    report['candidate']['test'] = evaluate_recordings(splits['test'], directory, verified)
    del verified
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    publish('baseline_test', 97)
    baseline = WhisperRuntime(base_model_id(), runtime_device(), processor_factory=processor_factory, model_factory=model_factory)
    report['baseline']['test'] = evaluate_recordings(splits['test'], directory, baseline)
    report['phase'] = 'completed'
    accepted, reason = activation_decision(report, dataset)
    report['activation'] = dict(accepted=accepted, reason=reason)
    publish('completed', 99)
    return loss_value
