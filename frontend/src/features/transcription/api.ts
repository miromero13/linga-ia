import { environment } from '@/environment'
import { apiRequest } from '@/lib/api-client'
import { createAuthenticatedWebSocket } from '@/lib/websocket-client'
import type { SourceLanguage } from './types'
import { PCM_CHANNELS, PCM_SAMPLE_RATE_HZ, STREAM_TIMESLICE_MS } from './types'

const AUDIO_FRAME_HEADER_SIZE = 12
const AUDIO_FRAME_MAGIC = [0x4c, 0x47, 0x41, 0x31] as const
const AUDIO_FRAME_VERSION = 1

export type TranscriptionResult = {
  sourceText: string
  translation: string | null
}

export type TranslationResult = {
  sourceLanguage: string
  sourceText: string
  translatedText: string
  targetLanguage: string
  modelMetadata: Record<string, unknown>
}

export type TranscriptionEvent = {
  type: string
  [key: string]: unknown
}

type TranscriptionStreamHandlers = {
  onEvent: (event: TranscriptionEvent) => void
  onError?: (message: string) => void
}

export type TranscriptionStream = {
  ready: Promise<void>
  sendAudio: (pcm: Uint8Array) => void
  stop: () => void
  close: () => void
}

export function createTranscriptionStream(
  language: SourceLanguage,
  handlers: TranscriptionStreamHandlers,
): TranscriptionStream {
  const socket = createAuthenticatedWebSocket('/ws')
  let stopRequested = false
  let errorReported = false
  let nextAudioSequence = 0
  let readyResolve: (() => void) | null = null
  let readyReject: ((reason: Error) => void) | null = null
  const ready = new Promise<void>((resolve, reject) => {
    readyResolve = resolve
    readyReject = reject
  })

  const reportError = (message: string) => {
    if (errorReported) return
    errorReported = true
    readyReject?.(new Error(message))
    handlers.onError?.(message)
  }

  socket.onopen = () => {
    socket.send(
      JSON.stringify({
        type: 'audio_start',
        encoding: 'pcm_s16le',
        sample_rate_hz: PCM_SAMPLE_RATE_HZ,
        channels: PCM_CHANNELS,
        language_code: language,
        timeslice_ms: STREAM_TIMESLICE_MS,
      }),
    )
  }
  socket.onmessage = (message) => {
    let event: TranscriptionEvent
    try {
      event = JSON.parse(message.data) as TranscriptionEvent
    } catch {
      reportError('El servicio de transcripción devolvió una respuesta inválida.')
      return
    }
    handlers.onEvent(event)
    if (event.type === 'audio_ready') {
      readyResolve?.()
      readyResolve = null
      readyReject = null
    }
    if (event.type === 'error' || event.type === 'asr_error') {
      const messageText = typeof event.message === 'string'
        ? event.message
        : 'El servicio de transcripción no pudo procesar el audio.'
      reportError(messageText)
    }
  }
  socket.onerror = () => {
    reportError('No se pudo conectar con el servicio de transcripción.')
  }
  socket.onclose = () => {
    if (!stopRequested) {
      reportError('La conexión con el servicio de transcripción se cerró inesperadamente.')
    }
  }

  return {
    ready,
    sendAudio: (pcm) => {
      if (socket.readyState !== WebSocket.OPEN) return
      const frame = new ArrayBuffer(AUDIO_FRAME_HEADER_SIZE + pcm.byteLength)
      const header = new DataView(frame, 0, AUDIO_FRAME_HEADER_SIZE)
      AUDIO_FRAME_MAGIC.forEach((byte, index) => header.setUint8(index, byte))
      header.setUint8(4, AUDIO_FRAME_VERSION)
      header.setUint8(5, 0)
      header.setUint16(6, 0, true)
      header.setUint32(8, nextAudioSequence, true)
      nextAudioSequence = (nextAudioSequence + 1) >>> 0
      new Uint8Array(frame, AUDIO_FRAME_HEADER_SIZE).set(pcm)
      socket.send(frame)
    },
    stop: () => {
      if (socket.readyState !== WebSocket.OPEN || stopRequested) return
      stopRequested = true
      socket.send(JSON.stringify({ type: 'audio_stop' }))
    },
    close: () => {
      stopRequested = true
      socket.close()
    },
  }
}

export async function translateText(
  sourceText: string,
  sourceLanguage: SourceLanguage,
  modelMetadata: Record<string, unknown> = {},
): Promise<TranslationResult> {
  const payload = await apiRequest<{
    source_language: string
    source_text: string
    translated_text: string
    target_language: string
    model_metadata: Record<string, unknown>
  }>('/translations', {
    method: 'POST',
    body: JSON.stringify({
      source_language: sourceLanguage,
      source_text: sourceText,
      model_metadata: modelMetadata,
    }),
  })
  return {
    sourceLanguage: payload.source_language,
    sourceText: payload.source_text,
    translatedText: payload.translated_text,
    targetLanguage: payload.target_language,
    modelMetadata: payload.model_metadata,
  }
}

export async function transcribePcm(
  pcm: Uint8Array,
  language: SourceLanguage,
): Promise<TranscriptionResult> {
  const requestBody = new ArrayBuffer(pcm.byteLength)
  new Uint8Array(requestBody).set(pcm)
  const response = await fetch(
    `${environment.apiBaseUrl}/transcribe?language_code=${encodeURIComponent(language)}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream' },
      body: requestBody,
    },
  )
  const payload = (await response.json()) as {
    source_text?: unknown
    translation?: unknown
    detail?: unknown
  }
  if (!response.ok) {
    throw new Error(typeof payload.detail === 'string' ? payload.detail : 'La transcripción falló.')
  }
  if (typeof payload.source_text !== 'string') {
    throw new Error('El backend no devolvió una respuesta de transcripción válida.')
  }
  return {
    sourceText: payload.source_text,
    translation: typeof payload.translation === 'string' ? payload.translation : null,
  }
}
