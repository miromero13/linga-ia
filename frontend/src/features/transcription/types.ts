export type CaptureStatus = 'inactive' | 'requesting' | 'recording' | 'transcribing' | 'error'
export type SourceLanguage = 'ayr' | 'quy'

export type PcmCapture = {
  audioContext: AudioContext
  processor: ScriptProcessorNode
  inputSamples: number[]
  pcmSamples: number[]
  resamplePosition: number
  resampleRatio: number
}

export const PCM_SAMPLE_RATE_HZ = 16_000
export const PCM_CHANNELS = 1
