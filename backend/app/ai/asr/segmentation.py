"""Deterministic fixed-duration PCM chunking for live ASR."""

PCM_SAMPLE_RATE_HZ = 16_000
PCM_BYTES_PER_SAMPLE = 2
CHUNK_DURATION_MS = 3_000
CHUNK_BYTES = PCM_SAMPLE_RATE_HZ * PCM_BYTES_PER_SAMPLE * CHUNK_DURATION_MS // 1000


class SpeechSegmenter:
    """Turn arbitrarily-framed PCM into approximately three-second chunks."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def ingest(self, pcm_data: bytes) -> list[bytes]:
        self._buffer.extend(pcm_data)
        segments: list[bytes] = []
        while len(self._buffer) >= CHUNK_BYTES:
            segments.append(bytes(self._buffer[:CHUNK_BYTES]))
            del self._buffer[:CHUNK_BYTES]
        return segments

    def flush(self) -> list[bytes]:
        """Flush a stop boundary, including a short final chunk."""
        if not self._buffer:
            return []
        segment = bytes(self._buffer)
        self._buffer.clear()
        return [segment]

    @property
    def active_pcm(self) -> bytes:
        """Return only the current uncommitted phrase, never prior segments."""
        return bytes(self._buffer)
