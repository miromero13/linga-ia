"""Unit tests for WER, chrF++ metrics and the OpenAI evaluation script."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.modules.translator.eval_metrics import compute_chrf_pp, compute_wer, corpus_chrf_pp, corpus_wer
from scripts import evaluate_openai_translation as eval_script


def test_wer_exact_match_and_case_punctuation_normalization():
    result = compute_wer("K'iriykita yakuwan jabónwan mayllay.", "k'iriykita yakuwan jabónwan mayllay")
    assert result.wer == 0.0
    assert result.edits == 0
    assert result.reference_words == 4


def test_wer_substitution_insertion_deletion():
    # 1 substitution ("chirita" vs "k'irita") out of 5 reference words -> 0.2
    result = compute_wer("habonwan yakuwan mayllakuy chay k'irita", "habonwan yakuwan mayllakuy chay chirita")
    assert result.edits == 1
    assert result.reference_words == 5
    assert result.wer == pytest.approx(0.2)


def test_corpus_wer_aggregates_edits_and_words():
    summary = corpus_wer([
        ("uno dos tres cuatro", "uno dos tres cinco"),  # 1 / 4
        ("hola mundo", "hola mundo"),                    # 0 / 2
    ])
    assert summary.edits == 1
    assert summary.reference_words == 6
    assert summary.wer == pytest.approx(1 / 6)


def test_chrf_pp_exact_vs_partial_vs_disjoint():
    exact = compute_chrf_pp("K'iriykita yakuwan jabón neutrowan mayllay.", "K'iriykita yakuwan jabón neutrowan mayllay.")
    variant = compute_chrf_pp("K'iriykita yakuwan jabón neutrowan mayllay.", "Kay k'iriykita yakuwan jabónwan mayllay.")
    disjoint = compute_chrf_pp("K'iriykita yakuwan mayllay.", "zzzzzz xxxxxx")

    assert exact.score == pytest.approx(100.0)
    assert 40.0 < variant.score < 95.0
    assert disjoint.score == pytest.approx(0.0)


def test_corpus_chrf_pp_handles_empty_input():
    summary = corpus_chrf_pp([])
    assert summary.score == 0.0


def test_evaluate_script_dry_run_on_template_csv(tmp_path: Path):
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "audio_path,texto_origen,texto_espanol\n"
        ",Wiksa sunquypi nanawan.,Tengo dolor en la boca del estómago.\n"
        ",K'iriykita yakuwan jabón neutrowan mayllay.,Lave la herida con agua y jabón neutro.\n",
        encoding="utf-8",
    )
    out_json = tmp_path / "report.json"
    exit_code = eval_script.main([
        "--csv", str(csv_file),
        "--mode", "translation",
        "--direction", "es-origin",
        "--dry-run",
        "--output-json", str(out_json),
    ])
    assert exit_code == 0
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["dry_run"] is True
    assert report["total_rows"] == 2
    assert report["rows_with_audio"] == 0
    assert report["direction"] == "Castellano -> Quechua"
    # Leave-one-out: each of the 2 rows gets the other 1 row as reference
    assert [item["references_used"] for item in report["items"]] == [1, 1]


def test_evaluate_script_full_mode_with_mocked_openai(tmp_path: Path, monkeypatch):
    audio_file = tmp_path / "clip1.wav"
    audio_file.write_bytes(b"RIFF....WAVEfmt ")
    csv_file = tmp_path / "bench.csv"
    csv_file.write_text(
        "audio_path,texto_origen,texto_espanol\n"
        "clip1.wav,K'iriykita yakuwan jabón neutrowan mayllay.,Lave la herida con agua y jabón neutro.\n"
        ",Wiksa sunquypi nanawan.,Tengo dolor en la boca del estómago.\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")

    with (
        patch.object(eval_script, "call_openai_transcribe", return_value="K'iriykita yakuwan jabón neutrowan mayllay") as mock_stt,
        patch.object(
            eval_script,
            "call_openai_translate",
            side_effect=[
                "Lave la herida con agua y jabón neutro.",
                "Tengo dolor en la boca del estómago.",
            ],
        ) as mock_translate,
    ):
        args = eval_script.build_parser().parse_args([
            "--csv", str(csv_file),
            "--mode", "full",
            "--direction", "origin-es",
        ])
        report = eval_script.evaluate(args)

    assert mock_stt.call_count == 1
    assert mock_translate.call_count == 2
    assert report["rows_with_audio"] == 1
    assert report["metrics"]["wer"] == 0.0
    assert report["metrics"]["chrf_pp"] == pytest.approx(100.0)
    assert report["items"][0]["asr_hypothesis"] == "K'iriykita yakuwan jabón neutrowan mayllay"
    assert report["items"][0]["wer"] == 0.0
    assert report["items"][0]["chrf_pp"] == pytest.approx(100.0)
