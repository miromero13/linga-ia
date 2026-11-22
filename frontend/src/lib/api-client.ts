import { environment } from '@/environment'
import { useAuthStore } from '@/stores/auth-store'

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const token = useAuthStore.getState().accessToken
  const response = await fetch(`${environment.apiBaseUrl}${path}`, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  })

  const payload = (await response.json().catch(() => null)) as { detail?: unknown } | null
  if (!response.ok) {
    const detail = typeof payload?.detail === 'string' ? payload.detail : 'La solicitud falló.'
    throw new ApiError(detail, response.status)
  }
  return payload as T
}
