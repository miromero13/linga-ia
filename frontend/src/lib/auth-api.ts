import { environment } from '@/environment'
import type { AuthUser } from '@/stores/auth-store'
import { userMessage } from '@/lib/user-messages'

export type AuthResponse = {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  user: AuthUser
}

export class AuthApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'AuthApiError'
    this.status = status
  }
}

async function requestAuth<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${environment.apiBaseUrl}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  })
  const payload = (await response.json().catch(() => null)) as { detail?: unknown } | null
  if (!response.ok) {
    const detail = typeof payload?.detail === 'string'
      ? userMessage(payload.detail, 'La solicitud de autenticación falló.')
      : 'La solicitud de autenticación contiene datos inválidos.'
    throw new AuthApiError(detail, response.status)
  }
  return payload as T
}

export function loginRequest(email: string, password: string): Promise<AuthResponse> {
  return requestAuth<AuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export function refreshRequest(): Promise<AuthResponse> {
  return requestAuth<AuthResponse>('/auth/refresh', { method: 'POST' })
}

let refreshPromise: Promise<AuthResponse> | null = null

export function refreshSession(): Promise<AuthResponse> {
  if (!refreshPromise) {
    refreshPromise = refreshRequest().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

export function logoutRequest(): Promise<void> {
  return requestAuth<void>('/auth/logout', { method: 'POST' })
}
