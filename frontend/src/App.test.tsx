import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import App from './App'
import { translateText } from '@/features/transcription/api'
import { useRecordingStore } from '@/stores/recording-store'

vi.mock('@/features/transcription/api', () => ({
  createTranscriptionStream: vi.fn(),
  translateText: vi.fn(),
}))

afterEach(() => {
  useRecordingStore.getState().reset()
  vi.resetAllMocks()
})

describe('manual translation', () => {
  it('translates typed Quechua without using microphone capture', async () => {
    vi.mocked(translateText).mockResolvedValue({
      sourceLanguage: 'quy',
      sourceText: 'rimaykullayki',
      translatedText: 'hola',
      targetLanguage: 'es',
      modelMetadata: { provider: 'local-nllb' },
    })

    render(<App />)
    fireEvent.change(screen.getByLabelText('Texto en idioma de origen'), {
      target: { value: 'rimaykullayki' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Traducir texto' }))

    await waitFor(() => expect(translateText).toHaveBeenCalledWith(
      'rimaykullayki',
      'quy',
      { workflow: 'manual-text' },
    ))
    expect(await screen.findByText('hola')).toBeInTheDocument()
  })
})
