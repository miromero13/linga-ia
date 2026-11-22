from app.ai.asr.metrics import compute_error_metrics, normalize_text


def test_normalize_text_preserves_diacritics_and_normalizes_apostrophes() -> None:
    assert normalize_text(" ¡ÁRBOL! l’ika A\u0301 ") == "árbol l'ika á"


def test_normalize_text_replaces_punctuation_with_word_boundaries() -> None:
    assert normalize_text("a,b — c") == "a b c"


def test_metrics_are_case_and_apostrophe_normalized() -> None:
    metrics = compute_error_metrics("L’ika á", "l'ika Á")

    assert metrics.wer == 0.0
    assert metrics.cer == 0.0
    assert metrics.word_edit_distance == 0
    assert metrics.reference_word_count == 2
    assert metrics.reference_character_count == 6


def test_metrics_report_insertion_and_deletion_distances() -> None:
    insertion = compute_error_metrics("a b", "a x b")
    deletion = compute_error_metrics("a b", "a")

    assert insertion.word_edit_distance == 1
    assert insertion.wer == 0.5
    assert deletion.word_edit_distance == 1
    assert deletion.wer == 0.5


def test_empty_reference_behavior_is_explicit() -> None:
    both_empty = compute_error_metrics("", "")
    insertion_only = compute_error_metrics("", "hola")
    deletion_only = compute_error_metrics("hola", "")

    assert both_empty.wer == 0.0
    assert both_empty.cer == 0.0
    assert insertion_only.wer is None
    assert insertion_only.cer is None
    assert insertion_only.word_edit_distance == 1
    assert insertion_only.character_edit_distance == 4
    assert deletion_only.wer == 1.0
    assert deletion_only.cer == 1.0
