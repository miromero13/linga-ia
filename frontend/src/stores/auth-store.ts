import { create } from 'zustand'
import { loginRequest, logoutRequest, refreshSession } from '@/lib/auth-api'

export type AuthUser = {
  id: number
  email: string
  display_name: string
  status: string
  roles: string[]
  permissions: string[]
}

type AuthState = {
  accessToken: string | null
  user: AuthUser | null
  status: 'unknown' | 'authenticated' | 'unauthenticated'
  setSession: (accessToken: string, user: AuthUser) => void
  hydrateSession: () => Promise<void>
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  clearSession: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  status: 'unknown',
  setSession: (accessToken, user) => set({ accessToken, user, status: 'authenticated' }),
  hydrateSession: async () => {
    try {
      const response = await refreshSession()
      set({ accessToken: response.access_token, user: response.user, status: 'authenticated' })
    } catch {
      set({ accessToken: null, user: null, status: 'unauthenticated' })
    }
  },
  login: async (email, password) => {
    const response = await loginRequest(email, password)
    set({ accessToken: response.access_token, user: response.user, status: 'authenticated' })
  },
  logout: async () => {
    try {
      await logoutRequest()
    } finally {
      set({ accessToken: null, user: null, status: 'unauthenticated' })
    }
  },
  clearSession: () => set({ accessToken: null, user: null, status: 'unauthenticated' }),
}))
