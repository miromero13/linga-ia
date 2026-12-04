import { useCallback, useEffect, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { ApiError, apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'

type Workflow = 'vitals' | 'consultation'
type Availability = { available: boolean; reason: string | null }
type ContextInfo = { id: string; patient: { id: number; display_name: string }; patient_language: { code: string; label: string }; professional_language: { code: 'es-BO'; label: 'Castellano' }; expires_at: string; lease_seconds: number }
type CreatedContext = { context: ContextInfo; owner_token: string }
type Owner = { id: string; token: string; channel: BroadcastChannel; heartbeat: number; pagehide: () => void; popup: Window }

export function TranslatorButton({ patientId, appointmentId, workflow, formActive }: { patientId: number; appointmentId?: number; workflow: Workflow; formActive: boolean }) {
  const [availability, setAvailability] = useState<Availability | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const owner = useRef<Owner | null>(null)
  const popupRef = useRef<Window | null>(null)
  const creating = useRef(false)
  const generation = useRef(0)
  const authStatus = useAuthStore((state) => state.status)
  const contextReady = Boolean(formActive && Number.isInteger(patientId) && patientId > 0 && Number.isInteger(appointmentId) && Number(appointmentId) > 0)

  const revokeOwner = useCallback(() => {
    const current = owner.current
    if (!current) return
    owner.current = null
    window.clearInterval(current.heartbeat)
    window.removeEventListener('pagehide', current.pagehide)
    current.channel.postMessage({ type: 'context-lost' })
    current.channel.close()
    if (!current.popup.closed) current.popup.close()
    if (popupRef.current === current.popup) popupRef.current = null
    void apiRequest<null>(`/translator/contexts/${encodeURIComponent(current.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: current.token }), keepalive: true }).catch(() => undefined)
  }, [])

  useEffect(() => {
    let active = true
    setAvailability(null)
    setError('')
    setLoading(false)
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
    const currentGeneration = ++generation.current
    return () => {
      if (generation.current === currentGeneration) generation.current++
      creating.current = false
      revokeOwner()
      const popup = popupRef.current
      if (popup && !popup.closed) popup.close()
      popupRef.current = null
    }
  }, [patientId, appointmentId, workflow, formActive, revokeOwner])

  useEffect(() => {
    if (authStatus === 'authenticated') return
    generation.current++
    creating.current = false
    const popup = popupRef.current
    if (popup && !popup.closed) popup.close()
    popupRef.current = null
    revokeOwner()
  }, [authStatus, revokeOwner])

  async function openTranslator() {
    if (!formActive || !contextReady || authStatus !== 'authenticated' || creating.current) return
    if (owner.current && !owner.current.popup.closed) { owner.current.popup.focus(); return }
    if (owner.current) revokeOwner()
    if (typeof BroadcastChannel === 'undefined') { setError('Este navegador no admite la comunicación segura entre pestañas necesaria para Traductor.'); return }
    const requestGeneration = generation.current
    const popup = window.open('about:blank', '_blank')
    if (!popup) { setError('Permití las ventanas emergentes para abrir Traductor.'); return }
    popupRef.current = popup
    creating.current = true
    setLoading(true)
    setError('')
    let created: CreatedContext | null = null
    try {
      const result = created = await apiRequest<CreatedContext>('/translator/contexts', { method: 'POST', body: JSON.stringify({ patient_id: patientId, appointment_id: appointmentId, workflow }) })
      if (generation.current !== requestGeneration || authStatus !== 'authenticated' || popup.closed) {
        await apiRequest<null>(`/translator/contexts/${encodeURIComponent(result.context.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: result.owner_token }), keepalive: true }).catch(() => undefined)
        if (!popup.closed) popup.close()
        if (popupRef.current === popup) popupRef.current = null
        return
      }
      const channel = new BroadcastChannel(`translator-context-${result.context.id}`)
      const current: Owner = { id: result.context.id, token: result.owner_token, channel, heartbeat: 0, pagehide: () => undefined, popup }
      owner.current = current
      current.heartbeat = window.setInterval(() => {
        void apiRequest<ContextInfo>(`/translator/contexts/${encodeURIComponent(current.id)}/heartbeat`, { method: 'POST', body: JSON.stringify({ owner_token: current.token }) }).catch(() => {
          if (owner.current === current) revokeOwner()
        })
      }, 15_000)
      channel.addEventListener('message', (event) => { if (event.data?.type === 'translator-closed' && owner.current === current) revokeOwner() })
      current.pagehide = () => { if (owner.current === current) revokeOwner() }
      window.addEventListener('pagehide', current.pagehide, { once: true })
      popup.location.replace(`/translator/${encodeURIComponent(result.context.id)}`)
    } catch (requestError) {
      if (owner.current?.popup === popup) revokeOwner()
      else if (created) await apiRequest<null>(`/translator/contexts/${encodeURIComponent(created.context.id)}/revoke`, { method: 'POST', body: JSON.stringify({ owner_token: created.owner_token }), keepalive: true }).catch(() => undefined)
      if (!popup.closed) popup.close()
      if (popupRef.current === popup) popupRef.current = null
      if (generation.current === requestGeneration) setError(requestError instanceof Error ? requestError.message : 'No se pudo abrir Traductor.')
    } finally {
      if (generation.current === requestGeneration) {
        creating.current = false
        setLoading(false)
      }
    }
  }

  if (!formActive) return null
  if (!contextReady || availability?.available !== true) {
    if (availability?.reason === 'unknown_language') return <p role="status" className="text-sm text-muted-foreground">Corregí el idioma materno del paciente antes de usar Traductor.</p>
    if (availability?.reason === 'unconfigured') return <div className="space-y-1"><p role="status" className="text-sm text-muted-foreground">Traductor no está disponible en este momento.</p>{error && <p role="alert" className="text-sm text-destructive">{error}</p>}</div>
    return null
  }
  return <div className="space-y-2"><Button type="button" variant="outline" disabled={loading} onClick={() => void openTranslator()}>{loading ? 'Abriendo Traductor…' : 'Traductor'}</Button>{error && <p role="alert" className="text-sm text-destructive">{error}</p>}</div>
}
