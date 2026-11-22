import { environment } from '@/environment'
import type { SourceLanguage } from './types'

export type TranscriptionResult = { sourceText: string }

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
  return { sourceText: payload.source_text }
}
