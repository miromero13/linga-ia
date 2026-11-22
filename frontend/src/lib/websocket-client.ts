import { environment } from '@/environment'
import { useAuthStore } from '@/stores/auth-store'

export function createAuthenticatedWebSocket(path: string): WebSocket {
  const token = useAuthStore.getState().accessToken
  const url = new URL(path, environment.apiBaseUrl.replace(/^http/, 'ws'))
  if (token) url.searchParams.set('access_token', token)
  return new WebSocket(url)
}
