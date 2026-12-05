import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ArrowLeftRight, Info, Languages, Loader2, Mic, Square, Volume2, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { useStagedTranslator } from './use-staged-translator'

type ContextInfo = { id: string; patient?: { id: number; display_name: string }; patient_language: { code: string; label: string }; professional_language: { code: 'es-BO'; label: 'Castellano' }; expires_at: string; lease_seconds: number }
type Phase = 'idle' | 'requesting' | 'recording' | 'processing' | 'playing' | 'finished'

export function TranslatorPage({ contextId: suppliedContextId, workflow, inline = false }: { contextId?: string; workflow?: 'vitals' | 'consultation' | 'standalone'; inline?: boolean } = {}) {
  const { contextId: routeContextId = '' } = useParams()
  const contextId = suppliedContextId ?? routeContextId
  const roles = useAuthStore((state) => state.user?.roles)
  const authStatus = useAuthStore((state) => state.status)
  const [context, setContext] = useState<ContextInfo | null>(null)
  const [speaker, setSpeaker] = useState<'patient' | 'professional'>('patient')
  const [replayUrl, setReplayUrl] = useState('')
  const [playbackDenied, setPlaybackDenied] = useState(false)
  const replayUrlRef = useRef('')
  const playerRef = useRef<HTMLAudioElement>(null)
  const translator = useStagedTranslator(contextId, (url) => { replayUrlRef.current = url; setReplayUrl(url) }, () => setPlaybackDenied(true))
  const phase: Phase = translator.phase

  const clearReplay = () => {
    if (replayUrlRef.current) URL.revokeObjectURL(replayUrlRef.current)
    replayUrlRef.current = ''
    setReplayUrl('')
    if (playerRef.current) { playerRef.current.pause(); playerRef.current.removeAttribute('src'); playerRef.current.load() }
  }

  useEffect(() => {
    let active = true
    const load = async () => {
      try {
        const info = await apiRequest<ContextInfo>(`/translator/contexts/${encodeURIComponent(contextId)}`)
        if (active) setContext(info)
      } catch { if (active) { setContext(null); void translator.cancel() } }
    }
    setContext(null)
    void load()
    const poll = window.setInterval(() => { void apiRequest<ContextInfo>(`/translator/contexts/${encodeURIComponent(contextId)}`).catch(() => { if (active) { setContext(null); void translator.cancel() } }) }, 5000)
    return () => { active = false; window.clearInterval(poll); void translator.cancel(); clearReplay() }
  // Context-scoped lifecycle; translator callbacks are stable for a context.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contextId])

  useEffect(() => { if (authStatus !== 'authenticated') void translator.cancel() }, [authStatus, roles, translator.cancel])

  const patientLang = context?.patient_language.label ?? 'Idioma seleccionado'
  const professionalLang = context?.professional_language.label ?? 'Castellano'
  const standalone = workflow === 'standalone'
  const professionalRoleLabel = workflow === 'vitals' || (!workflow && roles?.includes('Nurse')) ? 'Enfermera/o' : 'Doctor/a'
  const direction = speaker === 'patient' ? `${patientLang} → ${professionalLang}` : `${professionalLang} → ${patientLang}`
  const busy = translator.starting || translator.busy || phase === 'requesting' || phase === 'processing'
  const active = phase === 'requesting' || phase === 'recording' || phase === 'processing'
  const disabled = !context || busy || active
  const start = (who: 'patient' | 'professional') => { setSpeaker(who); setPlaybackDenied(false); clearReplay(); void translator.start(who) }
  const replay = () => { const player = playerRef.current; if (player) { player.currentTime = 0; void player.play().catch(() => setPlaybackDenied(true)) } }
  const textResults = (compact = false) => (
    <div className={compact ? 'space-y-1' : 'space-y-4'}>
      {translator.sourceTranscript && <p className={compact ? 'text-xs' : 'whitespace-pre-wrap text-base'}><strong className="mr-1 text-muted-foreground">Reconocimiento:</strong>{translator.sourceTranscript}</p>}
      {translator.translatedText && <p className={compact ? 'text-xs' : 'whitespace-pre-wrap text-xl leading-relaxed'}><strong className="mr-1 text-muted-foreground">Traducción:</strong>{translator.translatedText}</p>}
      {playbackDenied && <p role="status" className="text-xs text-muted-foreground">La reproducción automática fue bloqueada. Usá los controles de audio disponibles.</p>}
      {replayUrl && <Button type="button" variant="ghost" size="sm" onClick={replay}><Volume2 className="size-3.5" aria-hidden="true" />Repetir</Button>}
    </div>
  )
  const speakerSelect = <Select value={speaker} onValueChange={(value) => setSpeaker(value as 'patient' | 'professional')} disabled={disabled}>
    <SelectTrigger aria-label="Quién habla" className="h-8 w-auto min-w-40 bg-background text-xs"><SelectValue>{direction}</SelectValue></SelectTrigger>
    <SelectContent align="end" alignItemWithTrigger={false}><SelectItem value="patient">{standalone ? patientLang : 'Paciente'} · {patientLang} → {professionalLang}</SelectItem><SelectItem value="professional">{standalone ? professionalLang : professionalRoleLabel} · {professionalLang} → {patientLang}</SelectItem></SelectContent>
  </Select>
  const error = translator.error
  const player = <audio ref={playerRef} controls className={playbackDenied ? 'mt-2 h-9 w-full' : 'sr-only'} aria-label="Reproducir traducción de audio" data-translator-player />

  if (inline) return <section className="min-w-0" aria-label="Traductor clínico">
    <span className="sr-only">{context ? `${patientLang} ↔ ${professionalLang}` : 'Verificando acceso clínico'}</span>
    <div className="overflow-hidden rounded-lg border bg-muted/35">
      <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 px-3 py-2">
        <span className="inline-flex items-center gap-2 text-xs font-medium"><Languages className="size-3.5" aria-hidden="true" />Traductor <span role="status" aria-live="polite" className="text-muted-foreground">{phaseLabel(phase)}</span></span>
        <div className="flex flex-wrap items-center gap-1.5">{speakerSelect}<Button type="button" variant="ghost" size="icon-sm" aria-label="Invertir dirección de traducción" disabled={disabled} onClick={() => setSpeaker((value) => value === 'patient' ? 'professional' : 'patient')}><ArrowLeftRight className="size-3.5" /></Button><Button type="button" size="sm" disabled={!context || busy} variant={phase === 'recording' ? 'destructive' : 'default'} onClick={() => phase === 'recording' ? translator.stop() : start(speaker)}>{busy ? <Loader2 className="size-3.5 animate-spin" /> : phase === 'recording' ? <Square className="size-3" /> : <Mic className="size-3.5" />}{phase === 'recording' ? 'Detener' : busy ? 'Procesando…' : 'Grabar'}</Button>{active && <Button type="button" variant="ghost" size="icon-sm" aria-label="Cancelar intervención" onClick={() => void translator.cancel()}><X className="size-3.5" /></Button>}</div>
      </div>
      {error && <p role="alert" className="px-3 py-1.5 text-xs text-destructive">{error}</p>}{(translator.sourceTranscript || translator.translatedText || playbackDenied) && <div className="border-t px-3 py-2">{textResults(true)}</div>}{player}
    </div>
  </section>

  const standaloneView = <div className="grid min-w-0 gap-5 lg:grid-cols-[minmax(19rem,0.9fr)_minmax(0,1.4fr)]">
    <section className="flex flex-col justify-between gap-5 rounded-xl border bg-card p-5 shadow-xs sm:p-6" aria-label="Espacio de traducción">
      <div className="space-y-5"><div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3.5"><span role="status" aria-live="polite" className="text-sm font-medium">{phaseLabel(phase)}</span><span className="rounded-md bg-muted px-2.5 py-1 text-xs text-muted-foreground">{patientLang} ↔ {professionalLang}</span></div>
        <div className="grid gap-3 sm:grid-cols-2"><Button className="h-auto min-h-20 flex-col" disabled={disabled} onClick={() => start('patient')}><span>Habla {patientLang}</span><span className="text-xs font-normal">{patientLang} → {professionalLang}</span></Button><Button variant="outline" className="h-auto min-h-20 flex-col" disabled={disabled} onClick={() => start('professional')}><span>Habla {professionalLang}</span><span className="text-xs font-normal">{professionalLang} → {patientLang}</span></Button></div>
        <div className="flex flex-wrap gap-2"><Button variant="destructive" disabled={phase !== 'recording'} onClick={translator.stop}><Square className="size-3.5" />Detener</Button><Button variant="outline" disabled={!active} onClick={() => void translator.cancel()}><X className="size-4" />Cancelar</Button></div>
        {busy && <p role="status" className="text-sm text-muted-foreground"><Loader2 className="mr-2 inline size-4 animate-spin" />Procesando intervención…</p>}{error && <p role="alert" className="rounded-lg bg-destructive/10 p-3 text-xs text-destructive">{error}</p>}
      </div><p className="flex items-start gap-2 border-t pt-3.5 text-xs text-muted-foreground"><Info className="mt-0.5 size-3.5 shrink-0" />El audio se procesa externamente y la voz de respuesta es generada por IA. La calidad puede variar; no está validada para quechua, aymara o guaraní.</p>
    </section>
    <section className="flex min-h-72 flex-col rounded-xl border bg-card p-5 shadow-xs sm:p-6" aria-label="Resultado de traducción"><div className="flex items-center justify-between border-b pb-3.5"><h2 className="text-base font-semibold">Traducción</h2>{replayUrl && <Button variant="outline" size="sm" onClick={replay}>Repetir audio</Button>}</div><div className="flex flex-1 flex-col justify-center py-6">{textResults()}{!translator.sourceTranscript && !translator.translatedText && <><p className="py-6 text-center text-sm text-muted-foreground">La traducción aparecerá aquí cuando termine una intervención.</p><p className="text-xs text-muted-foreground">Grabá, detené, revisá reconocimiento y traducción, y escuchá o repetí.</p></>}</div>{player}</section>
  </div>

  if (standalone) return standaloneView
  return <main className="mx-auto min-h-screen w-full max-w-2xl space-y-6 bg-background px-4 py-6 text-foreground sm:px-8 lg:px-10"><header><h1 className="text-2xl font-semibold">Traductor</h1><p className="mt-2 text-sm text-muted-foreground">{context ? `${context.patient ? `${context.patient.display_name} · ` : ''}${patientLang} ↔ ${professionalLang}` : 'Verificando acceso…'}</p></header><p className="rounded-md bg-muted p-3 text-sm">El audio se procesa externamente; la voz de respuesta es generada por IA.</p><div className="grid gap-3 sm:grid-cols-2"><Button disabled={disabled} onClick={() => start('patient')}>Habla el paciente · {patientLang} → {professionalLang}</Button><Button variant="outline" disabled={disabled} onClick={() => start('professional')}>Habla {professionalRoleLabel} · {professionalLang} → {patientLang}</Button></div><div className="flex gap-3"><Button variant="destructive" disabled={phase !== 'recording'} onClick={translator.stop}>Detener</Button><Button variant="outline" disabled={!active} onClick={() => void translator.cancel()}>Cancelar intervención</Button></div>{busy && <p role="status">Procesando intervención…</p>}{error && <p role="alert">{error}</p>}{textResults()}{player}</main>
}

function phaseLabel(phase: Phase) {
  const labels: Record<Phase, string> = { idle: 'Listo', requesting: 'Micrófono…', recording: 'Grabando…', processing: 'Procesando…', playing: 'Reproduciendo…', finished: 'Listo' }
  return labels[phase]
}
