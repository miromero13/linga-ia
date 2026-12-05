import { environment } from '@/environment'
import { refreshSession } from '@/lib/auth-api'
import { useAuthStore } from '@/stores/auth-store'
import { userMessage } from '@/lib/user-messages'

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiRequest<T>(path: string, init?: RequestInit, allowRefresh = true): Promise<T> {
  const token = useAuthStore.getState().accessToken
  const response = await fetch(`${environment.apiBaseUrl}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  })

  const payload = (await response.json().catch(() => null)) as { detail?: unknown } | null
  if (response.status === 401 && allowRefresh && !path.startsWith('/auth/')) {
    try {
      const refreshed = await refreshSession()
      useAuthStore.getState().setSession(refreshed.access_token, refreshed.user)
      return apiRequest<T>(path, init, false)
    } catch {
      useAuthStore.getState().clearSession()
    }
  }
  if (!response.ok) {
    const detail = typeof payload?.detail === 'string'
      ? userMessage(payload.detail, 'La solicitud falló.')
      : 'La solicitud contiene datos inválidos.'
    throw new ApiError(detail, response.status)
  }
  return payload as T
}
