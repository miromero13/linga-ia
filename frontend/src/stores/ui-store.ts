import { create } from 'zustand'

type UiState = {
  selectedLanguage: 'ayr' | 'quy'
  setSelectedLanguage: (selectedLanguage: 'ayr' | 'quy') => void
}

export const useUiStore = create<UiState>((set) => ({
  selectedLanguage: 'quy',
  setSelectedLanguage: (selectedLanguage) => set({ selectedLanguage }),
}))
