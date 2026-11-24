import { create } from 'zustand'
import type { CaptureStatus, SourceLanguage } from '@/features/transcription/types'

type RecordingState = {
  status: CaptureStatus
  sourceLanguage: SourceLanguage
  sourceText: string
  translatedText: string
  error: string | null
  message: string | null
  setStatus: (status: CaptureStatus) => void
  setSourceLanguage: (sourceLanguage: SourceLanguage) => void
  setSourceText: (sourceText: string | ((current: string) => string)) => void
  setTranslatedText: (translatedText: string) => void
  setError: (error: string | null) => void
  setMessage: (message: string | null) => void
  reset: () => void
}

const initialState = {
  status: 'inactive' as CaptureStatus,
  sourceLanguage: 'quy' as SourceLanguage,
  sourceText: '',
  translatedText: '',
  error: null,
  message: null,
}

export const useRecordingStore = create<RecordingState>((set) => ({
  ...initialState,
  setStatus: (status) => set({ status }),
  setSourceLanguage: (sourceLanguage) => set({ sourceLanguage }),
  setSourceText: (sourceText) => set((state) => ({
    sourceText: typeof sourceText === 'function' ? sourceText(state.sourceText) : sourceText,
  })),
  setTranslatedText: (translatedText) => set({ translatedText }),
  setError: (error) => set({ error }),
  setMessage: (message) => set({ message }),
  reset: () => set(initialState),
}))
