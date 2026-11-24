from app.ai.asr.capabilities import SUPPORTED_LANGUAGE_CODES, language_capabilities


def test_language_capabilities_expose_supported_and_unavailable_models() -> None:
    capabilities = {item["code"]: item for item in language_capabilities()}

    assert SUPPORTED_LANGUAGE_CODES == {"ayr", "quy"}
    assert capabilities["quy"] == {
        "code": "quy",
        "label": "Quechua",
        "status": "supported",
        "model_family": "Whisper/MMS",
    }
    assert capabilities["ayr"]["status"] == "supported"
    assert capabilities["grn"] == {
        "code": "grn",
        "label": "Guaraní",
        "status": "unsupported",
        "model_family": None,
    }
