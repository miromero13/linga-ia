import { useEffect, useRef, useState } from 'react'
import { AlertCircle, Languages, Loader2, RotateCcw } from 'lucide-react'
import { AccessDenied } from '@/features/auth/guards'
import { useAuthStore } from '@/stores/auth-store'
import { apiRequest } from '@/lib/api-client'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { TranslatorPage } from './translator-page'

type Language = { code: 'qu' | 'ay' | 'gn'; label: string; enabled: boolean }
type CreatedContext = { context: { id: string }; owner_token: string }
const languages: Language[] = [
  { code: 'qu', label: 'Quechua', enabled: true },
  { code: 'ay', label: 'Aymara', enabled: false },
  { code: 'gn', label: 'Guaraní', enabled: false },
]

export function StandaloneTranslatorPage() {
  const roles = useAuthStore((state) => state.user?.roles)
  if (!roles?.some((role) => role === 'Administrative staff' || role === 'Administrator')) return <AccessDenied />
  return <StandaloneTranslator />
}

function StandaloneTranslator() {
  const authStatus = useAuthStore((state) => state.status)
  const [language, setLanguage] = useState<Language>(languages[0])
  const [contextId, setContextId] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const owner = useRef<CreatedContext | null>(null)

  useEffect(() => {
    let active = true
    let heartbeat = 0
    let pagehide = () => undefined
    const revoke = (created: CreatedContext, keepalive = true) => apiRequest<null>(`/translator/contexts/${encodeURIComponent(created.context.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: created.owner_token }), keepalive }, false).catch(() => undefined)
    owner.current = null
    setContextId('')
    setLoading(true)
    setError('')
    void apiRequest<CreatedContext>('/translator/contexts', { method: 'POST', body: JSON.stringify({ workflow: 'standalone', patient_language: language.code }) }).then((created) => {
      if (!active || authStatus !== 'authenticated') { void revoke(created); return }
      owner.current = created
      setContextId(created.context.id)
      setLoading(false)
      heartbeat = window.setInterval(() => {
        void apiRequest(`/translator/contexts/${encodeURIComponent(created.context.id)}/heartbeat`, { method: 'POST', body: JSON.stringify({ owner_token: created.owner_token }) }).catch(() => {
          if (owner.current === created) { setError('Se perdió la conexión con Traductor. Cambiá el idioma para iniciar otra sesión.'); setContextId('') }
        })
      }, 15_000)
      pagehide = () => { void revoke(created) }
      window.addEventListener('pagehide', pagehide, { once: true })
    }).catch((caught: unknown) => {
      if (!active) return
      setLoading(false)
      setError(caught instanceof Error ? caught.message : 'No se pudo iniciar Traductor.')
    })
    return () => {
      active = false
      window.clearInterval(heartbeat)
      window.removeEventListener('pagehide', pagehide)
      const current = owner.current
      owner.current = null
      if (current) void revoke(current)
    }
  }, [language, authStatus])

  return (
    <main className="min-h-full w-full space-y-6 bg-background px-4 py-6 text-foreground sm:px-8 lg:px-10">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b pb-5">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Languages className="size-5" aria-hidden="true" />
            </span>
            <h1 className="text-2xl font-semibold tracking-tight">Traductor</h1>
          </div>
          <p className="text-sm text-muted-foreground">
            Traducción de voz independiente entre Castellano y lenguas originarias, sin asociarla a una consulta o turno.
          </p>
        </div>

        <section className="flex flex-wrap items-center gap-2.5" aria-label="Configuración de idioma">
          <label htmlFor="standalone-language" className="text-xs font-medium text-muted-foreground">
            Idioma de traducción
          </label>
          <Select
            value={language.code}
            onValueChange={(code) => {
              const selected = languages.find((item) => item.code === code && item.enabled)
              if (selected) setLanguage(selected)
            }}
          >
            <SelectTrigger id="standalone-language" className="h-10 w-auto min-w-48 bg-card text-sm">
              <SelectValue>{language.label} ↔ Castellano</SelectValue>
            </SelectTrigger>
            <SelectContent align="end" alignItemWithTrigger={false} className="!w-auto min-w-(--anchor-width)">
              {languages.map((item) => (
                <SelectItem key={item.code} value={item.code} disabled={!item.enabled}>
                  {item.label} ↔ Castellano{item.enabled ? '' : ' (Próximamente)'}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </section>
      </header>

      {loading && (
        <div role="status" className="flex items-center gap-2.5 rounded-xl border bg-card p-6 text-sm text-muted-foreground">
          <Loader2 className="size-4 shrink-0 animate-spin" aria-hidden="true" />
          <span>Preparando Traductor…</span>
        </div>
      )}

      {!loading && error && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-destructive/30 bg-destructive/5 p-5">
          <p role="alert" className="flex items-center gap-2 text-sm text-destructive">
            <AlertCircle className="size-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </p>
          {!contextId && (
            <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={() => setLanguage({ ...language })}>
              <RotateCcw className="size-3.5" aria-hidden="true" />
              Reintentar
            </Button>
          )}
        </div>
      )}

      {!loading && !error && contextId && <TranslatorPage contextId={contextId} workflow="standalone" />}
    </main>
  )
}
