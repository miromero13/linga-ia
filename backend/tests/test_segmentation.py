from app.ai.asr.segmentation import CHUNK_BYTES, SpeechSegmenter


def test_ingest_commits_fixed_three_second_chunks() -> None:
    segmenter = SpeechSegmenter()
    assert segmenter.ingest(b"a" * (CHUNK_BYTES - 2)) == []
    chunks = segmenter.ingest(b"bc" + b"d" * CHUNK_BYTES)
    assert [len(chunk) for chunk in chunks] == [CHUNK_BYTES, CHUNK_BYTES]


def test_flush_returns_short_final_chunk() -> None:
    segmenter = SpeechSegmenter()
    segmenter.ingest(b"audio")
    assert segmenter.flush() == [b"audio"]
    assert segmenter.flush() == []
