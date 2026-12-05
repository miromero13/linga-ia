import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'

afterEach(() => {
  vi.unstubAllGlobals()
  useAuthStore.getState().clearSession()
})

describe('apiRequest token refresh', () => {
  it('shares one refresh request across concurrent 401 responses and retries both requests', async () => {
    const user = {
      id: 1,
      email: 'nurse@example.com',
      display_name: 'Nurse',
      status: 'active',
      roles: ['Nurse'],
      permissions: ['patients:read'],
    }
    useAuthStore.getState().setSession('expired-token', user)

    const refreshResponse = {
      access_token: 'refreshed-token',
      token_type: 'bearer',
      expires_in: 3600,
      user,
    }
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = new URL(String(input))
      if (url.pathname === '/auth/refresh') {
        return new Response(JSON.stringify(refreshResponse), { status: 200 })
      }

      const authorization = new Headers(init?.headers).get('Authorization')
      if (authorization === 'Bearer expired-token') {
        return new Response(JSON.stringify({ detail: 'Unauthorized' }), { status: 401 })
      }
      return new Response(JSON.stringify({ path: url.pathname, authorized: true }), { status: 200 })
    })
    vi.stubGlobal('fetch', fetchMock)

    const results = await Promise.all([
      apiRequest<{ path: string; authorized: boolean }>('/patients'),
      apiRequest<{ path: string; authorized: boolean }>('/appointments'),
    ])

    expect(results).toEqual([
      { path: '/patients', authorized: true },
      { path: '/appointments', authorized: true },
    ])
    const refreshCalls = fetchMock.mock.calls.filter(([input]) => new URL(String(input)).pathname === '/auth/refresh')
    expect(refreshCalls).toHaveLength(1)
    const successfulRetries = fetchMock.mock.calls.filter(([input, init]) =>
      ['/patients', '/appointments'].includes(new URL(String(input)).pathname)
      && new Headers(init?.headers).get('Authorization') === 'Bearer refreshed-token',
    )
    expect(successfulRetries).toHaveLength(2)
  })

  it('shares one refresh request when session hydration runs concurrently', async () => {
    const user = {
      id: 1,
      email: 'nurse@example.com',
      display_name: 'Nurse',
      status: 'active',
      roles: ['Nurse'],
      permissions: ['patients:read'],
    }
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({
      access_token: 'hydrated-token',
      token_type: 'bearer',
      expires_in: 3600,
      user,
    }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)

    await Promise.all([
      useAuthStore.getState().hydrateSession(),
      useAuthStore.getState().hydrateSession(),
    ])

    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(useAuthStore.getState().accessToken).toBe('hydrated-token')
    expect(useAuthStore.getState().status).toBe('authenticated')
  })
})
