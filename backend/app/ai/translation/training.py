"""Fresh-base adaptation, validation checkpoint selection and untouched final test."""
import os
from pathlib import Path

from ...core.config import settings
from .service import NLLBTranslator
from .training_dataset import prepare_dataset
from .training_evaluation import CheckpointSelector, activation_decision, evaluate_split
from .training_store import atomic_json


def train(rows, output: Path, *, tokenizer_factory=None, model_factory=None, epochs=None, progress=None):
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    epochs = epochs if epochs is not None else int(os.getenv('TRANSLATION_TRAINING_EPOCHS', '30'))
    if not 1 <= epochs <= 100:
        raise ValueError('Training epochs must be between 1 and 100.')
    prepared = prepare_dataset(rows)
    splits = prepared['splits']
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    atomic_json(output / 'dataset.json', prepared)
    report = dict(version=2, dataset=prepared['summary'],
                  split_ids={name: [row['id'] for row in values] for name, values in splits.items()},
                  grouping_rule=prepared['rule'], selection_metric='validation_chrf',
                  selected_epoch=None, test_used_for_selection=False,
                  phase='baseline_validation', baseline={}, candidate={}, activation=None)
    loss_value, current_epoch = None, 0

    def publish(phase, percent):
        report['phase'] = phase
        atomic_json(output / 'training-evaluation.json', report)
        if progress:
            progress(percent, current_epoch, loss_value)

    publish('baseline_validation', 0)
    torch.set_num_threads(min(torch.get_num_threads(), 4))
    torch.manual_seed(42)
    tokenizer_factory = tokenizer_factory or AutoTokenizer.from_pretrained
    model_factory = model_factory or AutoModelForSeq2SeqLM.from_pretrained
    base = settings.translation_model_id  # Always fresh; never the active checkpoint.
    tokenizer, model = tokenizer_factory(base), model_factory(base)
    provider = NLLBTranslator(model_id=base, device=settings.translation_device,
                              tokenizer_factory=lambda _: tokenizer, model_factory=lambda _: model)
    report['baseline']['validation'] = evaluate_split(splits['validation'], provider.translate)
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    for stack in (model.model.encoder, model.model.decoder):
        if not stack.layers:
            raise RuntimeError('Configured model has no encoder/decoder layers.')
        for layer in stack.layers[-2:]:
            for parameter in layer.parameters():
                parameter.requires_grad_(True)
        norm = getattr(stack, 'layer_norm', None)
        if norm is not None:
            for parameter in norm.parameters():
                parameter.requires_grad_(True)
    named_trainable = {name: parameter for name, parameter in model.named_parameters() if parameter.requires_grad}
    optimizer = torch.optim.AdamW(list(named_trainable.values()), lr=2e-4)
    tokenizer.src_lang, tokenizer.tgt_lang = 'quy_Latn', 'spa_Latn'
    examples = []
    # Deliberately encode ONLY training rows as labels. Validation and test
    # references are used by metrics, never by optimizer/backward calls.
    for row in splits['train']:
        encoded = tokenizer(row['source_text'], text_target=row['target_text'], return_tensors='pt')
        if max(encoded['input_ids'].shape[-1], encoded['labels'].shape[-1]) > 512:
            raise ValueError('A training phrase exceeds 512 tokens; split it into shorter phrases.')
        encoded['labels'][encoded['labels'] == tokenizer.pad_token_id] = -100
        examples.append(encoded)
    selector, best_weights, stale_evaluations = CheckpointSelector(), None, 0
    for epoch in range(epochs):
        current_epoch = epoch + 1
        model.train()
        for position, index in enumerate(torch.randperm(len(examples)).tolist()):
            inputs = {key: value.to(model.device) for key, value in examples[index].items()}
            optimizer.zero_grad(set_to_none=True)
            loss = model(**inputs, use_cache=False).loss
            if not torch.isfinite(loss):
                raise RuntimeError('Training produced a non-finite loss.')
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(named_trainable.values()), 1.0)
            optimizer.step()
            loss_value = float(loss.detach().cpu())
            publish('training', min(88, int((epoch + (position + 1) / len(examples)) * 88 / epochs)))
        if epoch == 0 or current_epoch % 5 == 0 or current_epoch == epochs:
            model.eval()
            publish('validation', min(88, int(current_epoch * 88 / epochs)))
            validation = evaluate_split(splits['validation'], provider.translate)
            if selector.consider(current_epoch, validation):
                best_weights = {name: parameter.detach().cpu().clone() for name, parameter in named_trainable.items()}
                stale_evaluations = 0
            else:
                stale_evaluations += 1
            report['candidate']['validation'] = selector.best_metrics
            report['selected_epoch'] = selector.best_epoch
            publish('validation', min(88, int(current_epoch * 88 / epochs)))
            if stale_evaluations >= 3:
                break
    # Restore the VALIDATION winner, not the last epoch or training-loss winner.
    with torch.no_grad():
        for name, parameter in named_trainable.items():
            parameter.copy_(best_weights[name].to(parameter.device))
    publish('saving', 90)
    model.eval()
    model.save_pretrained(output)
    tokenizer.save_pretrained(output)
    del provider, optimizer, model, stack, layer, norm, parameter, named_trainable, best_weights, loss, inputs
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    verified = NLLBTranslator(model_id=str(output), device=settings.translation_device,
                              tokenizer_factory=tokenizer_factory, model_factory=model_factory)
    reloaded_validation = evaluate_split(splits['validation'], verified.translate)
    if abs(reloaded_validation['chrf'] - selector.best_metrics['chrf']) > 1e-5:
        raise RuntimeError('Reloaded checkpoint does not match selected validation results.')
    report['candidate']['validation'] = reloaded_validation
    publish('final_test', 94)
    # Test is first touched after the checkpoint has been selected and restored.
    report['candidate']['test'] = evaluate_split(splits['test'], verified.translate)
    del verified
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    publish('baseline_test', 97)
    fresh_base = NLLBTranslator(model_id=base, device=settings.translation_device,
                                tokenizer_factory=tokenizer_factory, model_factory=model_factory)
    report['baseline']['test'] = evaluate_split(splits['test'], fresh_base.translate)
    accepted, reason = activation_decision(report)
    report['activation'] = dict(accepted=accepted, reason=reason)
    publish('completed', 99)
    return loss_value
