from app.ai.translation.training_store import validate_rows


def test_rejects_invalid_dataset_without_persisting(tmp_path):
    valid = [{"id": "1", "source_language": "quy", "source_text": "hola", "target_language": "es", "target_text": "hello"}]
    assert validate_rows(valid) == valid
    for bad in ([], valid * 2, [{**valid[0], "source_language": "ayr"}], [{**valid[0], "source_text": "x" * 2001}]):
        try:
            validate_rows(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid rows accepted")
    assert list(tmp_path.iterdir()) == []
