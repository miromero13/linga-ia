import { useEffect, useRef, useState } from 'react'
import { AlertCircle, Languages, Loader2 } from 'lucide-react'
import { ApiError, apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { TranslatorPage } from './translator-page'

type Workflow = 'vitals' | 'consultation'
type Availability = { available: boolean; reason: string | null }
type CreatedContext = { context: { id: string }; owner_token: string }

export function TranslatorButton({ patientId, appointmentId, workflow, formActive }: { patientId: number; appointmentId?: number; workflow: Workflow; formActive: boolean }) {
  const [availability, setAvailability] = useState<Availability | null>(null)
  const [error, setError] = useState('')
  const [contextId, setContextId] = useState('')
  const owner = useRef<CreatedContext | null>(null)
  const generation = useRef(0)
  const authStatus = useAuthStore((state) => state.status)
  const contextReady = Boolean(formActive && Number.isInteger(patientId) && patientId > 0 && Number.isInteger(appointmentId) && Number(appointmentId) > 0)

  useEffect(() => {
    let active = true
    setAvailability(null)
    setError('')
    setContextId('')
    if (!contextReady) return
    const query = new URLSearchParams({ patient_id: String(patientId), appointment_id: String(appointmentId), workflow })
    void apiRequest<Availability>(`/translator/availability?${query}`).then((result) => { if (active) setAvailability(result) }).catch((requestError: unknown) => {
      if (!active) return
      if (requestError instanceof ApiError && [401, 403, 404].includes(requestError.status)) { setAvailability({ available: false, reason: 'unauthorized' }); return }
      setAvailability({ available: false, reason: 'unconfigured' })
      setError('No se pudo verificar la disponibilidad de Traductor. Revisá la conexión e intentá actualizar la atención.')
    })
    return () => { active = false }
  }, [patientId, appointmentId, workflow, contextReady])

  useEffect(() => {
    if (!contextReady || availability?.available !== true || authStatus !== 'authenticated' || owner.current) return
    const requestGeneration = generation.current
    let active = true
    let created: CreatedContext | null = null
    let heartbeat = 0
    let onPageHide = () => undefined
    void apiRequest<CreatedContext>('/translator/contexts', { method: 'POST', body: JSON.stringify({ patient_id: patientId, appointment_id: appointmentId, workflow }) }).then((result) => {
      created = result
      if (!active || generation.current !== requestGeneration) {
        void apiRequest<null>(`/translator/contexts/${encodeURIComponent(result.context.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: result.owner_token }), keepalive: true }).catch(() => undefined)
        return
      }
      owner.current = result
      heartbeat = window.setInterval(() => {
        void apiRequest(`/translator/contexts/${encodeURIComponent(result.context.id)}/heartbeat`, { method: 'POST', body: JSON.stringify({ owner_token: result.owner_token }) }).catch(() => {
          if (owner.current === result) {
            setContextId('')
            setError('Se perdió el acceso a Traductor. Cerrá y volvé a abrir la atención para verificarlo.')
            setAvailability({ available: false, reason: 'unconfigured' })
          }
        })
      }, 15_000)
      onPageHide = () => { void apiRequest<null>(`/translator/contexts/${encodeURIComponent(result.context.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: result.owner_token }), keepalive: true }, false).catch(() => undefined) }
      window.addEventListener('pagehide', onPageHide, { once: true })
      setContextId(result.context.id)
    }).catch((requestError: unknown) => { if (active) setError(requestError instanceof Error ? requestError.message : 'No se pudo iniciar Traductor.') })
    return () => {
      active = false
      generation.current++
      window.clearInterval(heartbeat)
      window.removeEventListener('pagehide', onPageHide)
      const current = owner.current ?? created
      owner.current = null
      setContextId('')
      if (current) void apiRequest<null>(`/translator/contexts/${encodeURIComponent(current.context.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: current.owner_token }), keepalive: true }).catch(() => undefined)
    }
  }, [availability, authStatus, appointmentId, contextReady, patientId, workflow])

  useEffect(() => {
    if (authStatus === 'authenticated') return
    generation.current++
    const current = owner.current
    owner.current = null
    setContextId('')
    if (current) void apiRequest<null>(`/translator/contexts/${encodeURIComponent(current.context.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: current.owner_token }), keepalive: true }).catch(() => undefined)
  }, [authStatus])

  if (!formActive) return null
  if (!contextReady || availability?.available !== true) {
    if (availability?.reason === 'unknown_language') {
      return (
        <div role="status" className="flex items-center gap-2 rounded-lg border border-dashed bg-muted/30 px-3 py-2 text-xs text-muted-foreground">
          <AlertCircle className="size-3.5 shrink-0" aria-hidden="true" />
          <span>Corregí el idioma materno del paciente antes de usar Traductor.</span>
        </div>
      )
    }
    if (availability?.reason === 'unconfigured') {
      return (
        <div className="space-y-1 rounded-lg border border-dashed bg-muted/30 px-3 py-2">
          <p role="status" className="flex items-center gap-2 text-xs text-muted-foreground">
            <Languages className="size-3.5 shrink-0" aria-hidden="true" />
            <span>Traductor no está disponible en este momento.</span>
          </p>
          {error && <p role="alert" className="text-xs text-destructive">{error}</p>}
        </div>
      )
    }
    return null
  }
  return (
    <div className="min-w-0">
      {contextId ? (
        <TranslatorPage contextId={contextId} workflow={workflow} inline />
      ) : (
        <div role="status" className="flex items-center gap-2 rounded-lg border bg-muted/30 px-3 py-2 text-xs text-muted-foreground">
          {!error && <Loader2 className="size-3.5 shrink-0 animate-spin" aria-hidden="true" />}
          <span>{error || 'Preparando Traductor…'}</span>
        </div>
      )}
    </div>
  )
}
