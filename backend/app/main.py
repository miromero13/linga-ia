"""HTTP and WebSocket foundation for the LingaIA translator."""

import asyncio
from dataclasses import dataclass, field
import json
import logging
import math
import struct
from collections import deque
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .api.router import router as api_router
from .ai.asr.live import LiveASRCoordinator
from .ai.asr.segmentation import SpeechSegmenter
from .ai.translation import TranslationCoordinator

AUDIO_FRAME_HEADER_SIZE = 12
AUDIO_FRAME_MAGIC = b"LGA1"
AUDIO_FRAME_VERSION = 1
AUDIO_FRAME_FLAGS = 0
AUDIO_FRAME_RESERVED = 0
AUDIO_FRAME_HEADER = struct.Struct("<4sBBHI")
PCM_ENCODING = "pcm_s16le"
PCM_SAMPLE_RATE_HZ = 16_000
PCM_CHANNELS = 1
PCM_BYTES_PER_SAMPLE = 2
MAX_AUDIO_WINDOW_BYTES = PCM_SAMPLE_RATE_HZ * PCM_BYTES_PER_SAMPLE * 8
MAX_AUDIO_FRAME_PAYLOAD_BYTES = 128 * 1024
SUPPORTED_LANGUAGE_CODES = frozenset({"ayr", "quy"})

from .core.config import settings

frontend_origin = settings.frontend_origin
allowed_origins = [settings.frontend_origin]
if frontend_origin and frontend_origin not in allowed_origins:
    allowed_origins.append(frontend_origin)

app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description="Foundation transport for the LingaIA real-time voice translator.",
)
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

live_asr = LiveASRCoordinator()
translator = TranslationCoordinator()
logger = logging.getLogger(__name__)
MAX_LOG_DETAIL_LENGTH = 300


@dataclass
class InferenceSnapshot:
    """Identify the bounded PCM window submitted to one inference task."""

    generation: int
    pcm_data: bytes
    committed: bool = False
    segment_id: int = 0


@dataclass
class AudioSession:
    """Transient audio and inference state owned by one WebSocket."""

    language_code: str
    audio_window: bytearray = field(default_factory=bytearray)
    audio_generation: int = 0
    inference_task: asyncio.Task[str] | None = None
    inference_snapshot: InferenceSnapshot | None = None
    active: bool = True
    asr_failed: bool = False
    segmenter: SpeechSegmenter = field(default_factory=SpeechSegmenter)
    pending_segments: deque[tuple[int, bytes]] = field(
        default_factory=lambda: deque(maxlen=1)
    )
    next_segment_id: int = 1


@app.post("/transcribe")
async def transcribe(
    pcm_data: bytes = Body(..., media_type="application/octet-stream"),
    language_code: str = Query(...),
) -> dict[str, str | None]:
    """Transcribe one complete 16 kHz mono PCM recording."""

    language_code = language_code.strip()
    if language_code not in SUPPORTED_LANGUAGE_CODES:
        raise HTTPException(status_code=400, detail="Unsupported ASR language.")
    if not pcm_data or len(pcm_data) % PCM_BYTES_PER_SAMPLE:
        raise HTTPException(
            status_code=400,
            detail="PCM audio must contain complete 16-bit samples.",
        )

    try:
        await live_asr.ensure_language(language_code)
        source_text = await live_asr.transcribe(
            pcm_data,
            language_code,
            sample_rate_hz=PCM_SAMPLE_RATE_HZ,
            channels=PCM_CHANNELS,
        )
    except Exception as exception:
        logger.warning(
            "Complete audio transcription failed language=%s detail=%s",
            language_code,
            bounded_log_detail(exception),
        )
        raise HTTPException(status_code=503, detail=describe_asr_exception(exception)) from exception

    try:
        translation = await translator.translate(source_text, language_code)
    except Exception as exception:
        logger.warning(
            "Complete audio translation failed language=%s detail=%s",
            language_code,
            bounded_log_detail(exception),
        )
        raise HTTPException(
            status_code=503,
            detail=describe_translation_exception(exception),
        ) from exception

    return {"source_text": source_text, "translation": translation}


async def send_protocol_error(
    websocket: WebSocket, code: str, message: str
) -> None:
    """Send a stable, provider-independent protocol error event."""

    await websocket.send_json({"type": "error", "code": code, "message": message})


async def send_asr_error(websocket: WebSocket, code: str, message: str) -> None:
    """Send an actionable provider-independent ASR error event."""

    await websocket.send_json(
        {"type": "asr_error", "code": code, "message": message}
    )


def is_valid_timeslice(value: object) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and value > 0
    )


def describe_asr_exception(exception: Exception) -> str:
    detail = str(exception).strip()
    if detail:
        return detail
    return "Live ASR is unavailable. Install the optional ASR extra and model dependencies."


def describe_translation_exception(exception: Exception) -> str:
    detail = str(exception).strip()
    if detail:
        return detail
    return (
        "Google Translation is unavailable. Set GOOGLE_TRANSLATE_API_KEY in the backend environment."
    )


def bounded_log_detail(exception: Exception) -> str:
    detail = describe_asr_exception(exception)
    if len(detail) <= MAX_LOG_DETAIL_LENGTH:
        return detail
    return f"{detail[: MAX_LOG_DETAIL_LENGTH - 1]}…"


def schedule_inference(
    session: AudioSession, coordinator: LiveASRCoordinator
) -> None:
    """Schedule only the next complete committed segment for inference."""

    if (
        session.asr_failed
        or session.inference_task is not None
        or not session.pending_segments
    ):
        return

    segment_id, pcm_data = session.pending_segments.popleft()
    logger.info(
        "Starting live ASR inference language=%s segment_id=%d bytes=%d",
        session.language_code,
        segment_id,
        len(pcm_data),
    )
    snapshot = InferenceSnapshot(session.audio_generation, pcm_data, True, segment_id)
    session.inference_snapshot = snapshot
    session.inference_task = asyncio.create_task(
        coordinator.transcribe(
            snapshot.pcm_data,
            session.language_code,
            sample_rate_hz=PCM_SAMPLE_RATE_HZ,
            channels=PCM_CHANNELS,
        )
    )


async def await_inference(
    session: AudioSession,
) -> tuple[InferenceSnapshot, str] | None:
    """Await and retire the current task without cancelling thread work."""

    task = session.inference_task
    snapshot = session.inference_snapshot
    if task is None or snapshot is None:
        return None

    try:
        text = await task
    finally:
        if session.inference_task is task:
            session.inference_task = None
            session.inference_snapshot = None

    return snapshot, text


async def reap_inference(
    websocket: WebSocket,
    session: AudioSession,
    coordinator: LiveASRCoordinator,
) -> None:
    """Emit a completed committed segment without blocking audio reception."""

    task = session.inference_task
    if task is None or not task.done():
        return

    try:
        result = await await_inference(session)
    except Exception as exception:
        session.asr_failed = True
        logger.warning(
            "Live ASR inference failed language=%s detail=%s",
            session.language_code,
            bounded_log_detail(exception),
        )
        await send_asr_error(
            websocket,
            "asr_inference_failed",
            describe_asr_exception(exception),
        )
        return

    if result is None:
        return

    snapshot, text = result
    if not session.active:
        return
    if snapshot.committed:
        await websocket.send_json(
            {
                "type": "transcript",
                "status": "final",
                "text": text,
                "language_code": session.language_code,
                "committed": True,
                "segment_id": snapshot.segment_id,
            }
        )
        schedule_inference(session, coordinator)


async def finish_inference(
    websocket: WebSocket,
    session: AudioSession,
    coordinator: LiveASRCoordinator,
) -> None:
    """Flush the active phrase and drain committed segments in order."""

    for segment in session.segmenter.flush():
        session.pending_segments.append((session.next_segment_id, segment))
        session.next_segment_id += 1
    schedule_inference(session, coordinator)
    try:
        while session.pending_segments or session.inference_task is not None:
            schedule_inference(session, coordinator)
            result = await await_inference(session)
            if result is None:
                break
            snapshot, text = result
            if snapshot.committed:
                await websocket.send_json(
                    {
                        "type": "transcript",
                        "status": "final",
                        "text": text,
                        "language_code": session.language_code,
                        "committed": True,
                        "segment_id": snapshot.segment_id,
                    }
                )
                continue
            raise RuntimeError("Unexpected non-committed inference snapshot")
    except Exception as exception:
        session.asr_failed = True
        logger.warning(
            "Live ASR inference failed while stopping language=%s detail=%s",
            session.language_code,
            bounded_log_detail(exception),
        )
        await send_asr_error(
            websocket,
            "asr_inference_failed",
            describe_asr_exception(exception),
        )


async def receive_message(
    websocket: WebSocket,
    session: AudioSession | None,
    coordinator: LiveASRCoordinator,
) -> dict[str, Any]:
    """Receive control/audio input while reaping completed live inference."""

    receive_task = asyncio.create_task(websocket.receive())
    try:
        while True:
            wait_tasks: set[asyncio.Task[Any]] = {receive_task}
            inference_task = session.inference_task if session is not None else None
            if inference_task is not None:
                wait_tasks.add(inference_task)

            done, _ = await asyncio.wait(
                wait_tasks,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if receive_task in done:
                return receive_task.result()

            if session is not None:
                await reap_inference(websocket, session, coordinator)
    finally:
        if not receive_task.done():
            receive_task.cancel()
            await asyncio.gather(receive_task, return_exceptions=True)


def validate_audio_frame(
    binary_data: bytes, expected_sequence: int
) -> tuple[int, int, int, int] | tuple[None, str, str]:
    """Validate one LGA1 frame and return sequence, payload size, and next sequence."""

    if len(binary_data) < AUDIO_FRAME_HEADER_SIZE:
        return None, "invalid_audio_frame", "Audio frame header is too short."

    magic, version, flags, reserved, sequence = AUDIO_FRAME_HEADER.unpack_from(
        binary_data
    )
    if magic != AUDIO_FRAME_MAGIC:
        return None, "invalid_audio_frame", "Audio frame magic is invalid."
    if version != AUDIO_FRAME_VERSION:
        return None, "unsupported_audio_frame_version", "Audio frame version is unsupported."
    if flags != AUDIO_FRAME_FLAGS or reserved != AUDIO_FRAME_RESERVED:
        return None, "invalid_audio_frame", "Audio frame flags or reserved bytes are invalid."

    payload_size = len(binary_data) - AUDIO_FRAME_HEADER_SIZE
    if payload_size == 0:
        return None, "invalid_audio_frame", "Audio frame payload is empty."

    sequence_delta = (sequence - expected_sequence) & 0xFFFFFFFF
    if sequence_delta >= 0x80000000:
        return None, "stale_audio_sequence", "Audio frame sequence is stale or out of order."

    dropped_before = sequence_delta
    next_sequence = (sequence + 1) & 0xFFFFFFFF
    return sequence, payload_size, dropped_before, next_sequence


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """Handle the stateless provider-independent v1 audio transport.

    Each WebSocket owns its expected sequence number. Binary messages use a
    12-byte little-endian ``LGA1`` header followed by the PCM audio payload:
    magic (4), version (1), flags (1), reserved (2), and sequence (4).
    WebSocket message boundaries are the frame boundaries.
    """

    await websocket.accept()
    await websocket.send_json({"type": "ready"})
    expected_sequence = 0
    audio_session: AudioSession | None = None

    try:
        while True:
            message = await receive_message(websocket, audio_session, live_asr)

            if message.get("type") == "websocket.disconnect":
                break

            binary_data = message.get("bytes")
            if binary_data is not None:
                frame_result = validate_audio_frame(binary_data, expected_sequence)
                if frame_result[0] is None:
                    _, code, error_message = frame_result
                    await send_protocol_error(websocket, code, error_message)
                    continue

                sequence, payload_size, dropped_before, next_sequence = frame_result
                if audio_session is None:
                    await send_protocol_error(
                        websocket,
                        "audio_not_started",
                        "Start an audio session before sending PCM audio.",
                    )
                    continue
                if payload_size % PCM_BYTES_PER_SAMPLE != 0:
                    await send_protocol_error(
                        websocket,
                        "invalid_pcm_audio",
                        "PCM audio payload must contain complete 16-bit samples.",
                    )
                    continue
                if payload_size > MAX_AUDIO_FRAME_PAYLOAD_BYTES:
                    await send_protocol_error(
                        websocket,
                        "audio_frame_too_large",
                        "PCM audio frame exceeds the maximum accepted payload size.",
                    )
                    continue

                expected_sequence = next_sequence
                audio_session.audio_window.extend(
                    binary_data[AUDIO_FRAME_HEADER_SIZE:]
                )
                if len(audio_session.audio_window) > MAX_AUDIO_WINDOW_BYTES:
                    del audio_session.audio_window[:-MAX_AUDIO_WINDOW_BYTES]
                audio_session.audio_generation += 1
                committed_segments = audio_session.segmenter.ingest(
                    binary_data[AUDIO_FRAME_HEADER_SIZE:]
                )
                for segment in committed_segments:
                    audio_session.pending_segments.append(
                        (audio_session.next_segment_id, segment)
                    )
                    audio_session.next_segment_id += 1
                if committed_segments:
                    schedule_inference(audio_session, live_asr)
                acknowledgement: dict[str, int] = {
                    "type": "audio_ack",
                    "sequence": sequence,
                    "bytes": payload_size,
                }
                if dropped_before > 0:
                    acknowledgement["dropped_before"] = dropped_before
                await websocket.send_json(acknowledgement)
                await reap_inference(websocket, audio_session, live_asr)
                continue

            text_data = message.get("text")
            if text_data is None:
                await send_protocol_error(
                    websocket, "unsupported_message", "Unsupported WebSocket frame."
                )
                continue

            try:
                payload: Any = json.loads(text_data)
            except json.JSONDecodeError:
                await send_protocol_error(
                    websocket, "invalid_json", "Invalid JSON message."
                )
                continue

            if not isinstance(payload, dict):
                await send_protocol_error(
                    websocket, "unsupported_message", "Unsupported message type."
                )
                continue

            message_type = payload.get("type")
            if message_type == "ping":
                await websocket.send_json({"type": "pong"})
            elif message_type == "audio_start":
                encoding = payload.get("encoding")
                sample_rate_hz = payload.get("sample_rate_hz")
                channels = payload.get("channels")
                language_code = payload.get("language_code")
                timeslice_ms = payload.get("timeslice_ms")
                if (
                    encoding != PCM_ENCODING
                    or isinstance(sample_rate_hz, bool)
                    or sample_rate_hz != PCM_SAMPLE_RATE_HZ
                    or isinstance(channels, bool)
                    or channels != PCM_CHANNELS
                    or not isinstance(language_code, str)
                    or language_code not in SUPPORTED_LANGUAGE_CODES
                    or not is_valid_timeslice(timeslice_ms)
                ):
                    await send_protocol_error(
                        websocket,
                        "invalid_audio_start",
                        "audio_start requires pcm_s16le, 16000 Hz, mono audio, a supported language_code, and a positive timeslice_ms.",
                    )
                    continue

                if audio_session is not None:
                    await send_protocol_error(
                        websocket,
                        "audio_already_started",
                        "Stop the current audio session before starting another.",
                    )
                    continue

                try:
                    logger.info("Loading live ASR model language=%s", language_code)
                    await websocket.send_json(
                        {
                            "type": "asr_loading",
                            "language_code": language_code,
                            "message": "Loading the speech recognition model.",
                        }
                    )
                    await live_asr.ensure_language(language_code)
                    live_asr.begin_capture(language_code)
                    logger.info("Loaded live ASR model language=%s", language_code)
                except Exception as exception:
                    logger.warning(
                        "Live ASR model load failed language=%s detail=%s",
                        language_code,
                        bounded_log_detail(exception),
                    )
                    await send_asr_error(
                        websocket, "asr_unavailable", describe_asr_exception(exception)
                    )
                    continue

                expected_sequence = 0
                audio_session = AudioSession(language_code=language_code)
                await websocket.send_json(
                    {
                        "type": "audio_ready",
                        "encoding": PCM_ENCODING,
                        "sample_rate_hz": PCM_SAMPLE_RATE_HZ,
                        "channels": PCM_CHANNELS,
                        "language_code": language_code,
                        "timeslice_ms": timeslice_ms,
                    }
                )
            elif message_type == "audio_stop":
                if audio_session is not None:
                    await finish_inference(websocket, audio_session, live_asr)
                    audio_session.active = False
                    live_asr.end_capture()
                    audio_session.audio_window.clear()
                    audio_session = None
                expected_sequence = 0
                await websocket.send_json({"type": "audio_stopped"})
            else:
                await send_protocol_error(
                    websocket, "unsupported_message", "Unsupported message type."
                )
    except WebSocketDisconnect:
        pass
    finally:
        if audio_session is not None:
            audio_session.active = False
            if audio_session.inference_task is not None:
                try:
                    await await_inference(audio_session)
                except Exception:
                    pass
            audio_session.audio_window.clear()
            live_asr.end_capture()
