import type { PcmCapture } from './types'
import {
  PCM_CHANNELS,
  PCM_SAMPLE_RATE_HZ,
  STREAM_CHUNK_SAMPLES,
} from './types'

export function pcmToBytes(samples: number[]): Uint8Array {
  const bytes = new Uint8Array(samples.length * 2)
  const view = new DataView(bytes.buffer)
  samples.forEach((sample, index) => {
    const clamped = Math.max(-1, Math.min(1, sample))
    const pcmSample = clamped < 0 ? clamped * 32_768 : clamped * 32_767
    view.setInt16(index * 2, Math.round(pcmSample), true)
  })
  return bytes
}

export function describeCaptureError(error: unknown): string {
  const errorName =
    typeof error === 'object' && error !== null && 'name' in error
      ? (error as { name?: unknown }).name
      : undefined

  switch (errorName) {
    case 'NotAllowedError':
    case 'PermissionDeniedError':
      return 'Se denegó el permiso para usar el micrófono. Verifique el permiso del navegador y ejecute la aplicación en localhost o mediante HTTPS.'
    case 'NotFoundError':
      return 'No se encontró un micrófono disponible.'
    case 'NotReadableError':
      return 'El micrófono está ocupado o no se puede leer. Cierre otras aplicaciones que lo estén usando y vuelva a intentarlo.'
    default:
      return 'No se pudo iniciar la captura del micrófono. Verifique los permisos y vuelva a intentarlo.'
  }
}

export function createPcmCapture(
  stream: MediaStream,
  onPcmChunk?: (pcm: Uint8Array) => void,
): PcmCapture {
  const AudioContextConstructor =
    window.AudioContext ??
    (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  if (!AudioContextConstructor) {
    throw new Error('Este navegador no admite la captura PCM necesaria para el reconocimiento.')
  }

  const audioContext = new AudioContextConstructor({ sampleRate: PCM_SAMPLE_RATE_HZ })
  const source = audioContext.createMediaStreamSource(stream)
  const processor = audioContext.createScriptProcessor(4096, PCM_CHANNELS, PCM_CHANNELS)
  const silentOutput = audioContext.createGain()
  silentOutput.gain.value = 0
  source.connect(processor)
  processor.connect(silentOutput)
  silentOutput.connect(audioContext.destination)

  const capture: PcmCapture = {
    audioContext,
    processor,
    inputSamples: [],
    pcmSamples: [],
    pendingSamples: [],
    resamplePosition: 0,
    resampleRatio: audioContext.sampleRate / PCM_SAMPLE_RATE_HZ,
    onPcmChunk,
  }
  processor.onaudioprocess = (event) => {
    event.outputBuffer.getChannelData(0).fill(0)
    capture.inputSamples.push(...event.inputBuffer.getChannelData(0))
    while (capture.resamplePosition + 1 < capture.inputSamples.length) {
      const index = Math.floor(capture.resamplePosition)
      const fraction = capture.resamplePosition - index
      const sample =
        capture.inputSamples[index] +
        (capture.inputSamples[index + 1] - capture.inputSamples[index]) * fraction
      capture.pcmSamples.push(sample)
      capture.pendingSamples.push(sample)
      capture.resamplePosition += capture.resampleRatio
      const consumed = Math.floor(capture.resamplePosition)
      if (consumed > 0) {
        capture.inputSamples = capture.inputSamples.slice(consumed)
        capture.resamplePosition -= consumed
      }
    }
    emitReadyChunks(capture)
  }
  void audioContext.resume()
  return capture
}

function emitReadyChunks(capture: PcmCapture): void {
  if (!capture.onPcmChunk) return
  while (capture.pendingSamples.length >= STREAM_CHUNK_SAMPLES) {
    const samples = capture.pendingSamples.splice(0, STREAM_CHUNK_SAMPLES)
    capture.onPcmChunk(pcmToBytes(samples))
  }
}

export function flushPcmCapture(capture: PcmCapture | null): void {
  if (!capture?.onPcmChunk || capture.pendingSamples.length === 0) return
  const samples = capture.pendingSamples.splice(0)
  capture.onPcmChunk(pcmToBytes(samples))
}

export function releasePcmCapture(capture: PcmCapture | null): void {
  if (!capture) return
  capture.processor.onaudioprocess = null
  try {
    capture.processor.disconnect()
  } catch {
    // The graph may already be disconnected during browser shutdown.
  }
  void capture.audioContext.close().catch(() => undefined)
}
