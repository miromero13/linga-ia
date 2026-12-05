const configuredApiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim()

if (!configuredApiBaseUrl) {
  throw new Error('Falta configurar VITE_API_BASE_URL en frontend/.env')
}

function resolveApiBaseUrl(configuredUrl: string): string {
  if (typeof window === 'undefined') return configuredUrl

  const apiUrl = new URL(configuredUrl, window.location.origin)
  const loopbackHosts = new Set(['localhost', '127.0.0.1', '::1'])
  if (loopbackHosts.has(window.location.hostname) && loopbackHosts.has(apiUrl.hostname)) {
    apiUrl.hostname = window.location.hostname
  }
  return apiUrl.toString().replace(/\/$/, '')
}

export const environment = {
  apiBaseUrl: resolveApiBaseUrl(configuredApiBaseUrl),
} as const
