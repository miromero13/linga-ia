export type CaptureStatus =
  | 'inactive'
  | 'requesting'
  | 'connecting'
  | 'recording'
  | 'processing'
  | 'success'
  | 'error'

export type SourceLanguage = 'ayr' | 'quy'

export type PcmCapture = {
  audioContext: AudioContext
  processor: ScriptProcessorNode
  inputSamples: number[]
  pcmSamples: number[]
  pendingSamples: number[]
  resamplePosition: number
  resampleRatio: number
  onPcmChunk?: (pcm: Uint8Array) => void
}

export const PCM_SAMPLE_RATE_HZ = 16_000
export const PCM_CHANNELS = 1
export const STREAM_TIMESLICE_MS = 500
export const STREAM_CHUNK_SAMPLES = (PCM_SAMPLE_RATE_HZ * STREAM_TIMESLICE_MS) / 1000
