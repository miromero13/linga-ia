import { useCallback, useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { apiRequest } from '@/lib/api-client'

type ContextInfo = { id: string; patient: { id: number; display_name: string }; patient_language: { code: string; label: string }; professional_language: { code: 'es-BO'; label: 'Castellano' }; expires_at: string; lease_seconds: number }
type Call = { call_id: string; sdp_answer: string; max_session_seconds: number; idle_timeout_seconds: number }
type RealtimeEvent = { type?: string; delta?: string; transcript?: string; response?: { status?: string }; error?: { code?: string } }
type Phase = 'idle' | 'requesting' | 'connecting' | 'recording' | 'committing' | 'generating' | 'playing' | 'finished'
type StartAttempt = { cancelled: boolean; stream: MediaStream | null }
type ActiveCall = { pc: RTCPeerConnection; microphone: MediaStream; remote: MediaStream; recorder: MediaRecorder | null; chunks: Blob[]; callId: string; audio: HTMLAudioElement; audioContext: AudioContext; analyser: AnalyserNode; frame: number; timer: number; playbackTimer: number; channel: RTCDataChannel; committed: boolean; responseRequested: boolean; completed: boolean; outputStopped: boolean; finishing: boolean; recordingStarted: boolean; lastActivity: number; closed: boolean }

export function TranslatorPage() {
  const { contextId = '' } = useParams()
  const [context, setContext] = useState<ContextInfo | null>(null)
  const [phase, setPhase] = useState<Phase>('connecting')
  const [error, setError] = useState('')
  const [transcript, setTranscript] = useState('')
  const [busy, setBusy] = useState(false)
  const [starting, setStarting] = useState(false)
  const [replayUrl, setReplayUrl] = useState('')
  const [playbackDenied, setPlaybackDenied] = useState(false)
  const [level, setLevel] = useState(0)
  const [hasCall, setHasCall] = useState(false)
  const audioRef = useRef<HTMLAudioElement>(null)
  const connection = useRef<ActiveCall | null>(null)
  const startAttempt = useRef<StartAttempt | null>(null)
  const channel = useRef<BroadcastChannel | null>(null)
  const lost = useRef(false)
  const mounted = useRef(false)
  const replayRef = useRef('')
  const stopTimer = useRef(0)
  const stopStarted = useRef(false)

  const clearReplay = useCallback(() => {
    if (replayRef.current) URL.revokeObjectURL(replayRef.current)
    replayRef.current = ''
    setReplayUrl('')
  }, [])

  const cleanup = useCallback(async (notify = true) => {
    const active = connection.current
    if (!active || active.closed) return
    active.closed = true
    connection.current = null
    cancelAnimationFrame(active.frame)
    window.clearTimeout(active.timer)
    window.clearTimeout(active.playbackTimer)
    try { if (active.recorder?.state === 'recording') active.recorder.stop() } catch { /* Already stopped by the recorder. */ }
    active.chunks.length = 0
    active.microphone.getTracks().forEach((track) => track.stop())
    active.remote.getTracks().forEach((track) => track.stop())
    active.pc.getSenders().forEach((sender) => { try { void sender.replaceTrack(null) } catch { /* Peer is closing. */ }; sender.track?.stop() })
    active.pc.close()
    active.audio.pause()
    active.audio.srcObject = null
    active.audio.removeAttribute('src')
    active.audio.load()
    await active.audioContext.close().catch(() => undefined)
    if (notify && active.callId) await apiRequest<null>(`/translator/contexts/${encodeURIComponent(contextId)}/calls/${encodeURIComponent(active.callId)}/close`, { method: 'POST', body: '{}' }).catch(() => undefined)
    if (mounted.current) setHasCall(false)
  }, [contextId])

  const revokePage = useCallback(() => {
    if (lost.current) return
    lost.current = true
    const attempt = startAttempt.current
    if (attempt) { attempt.cancelled = true; attempt.stream?.getTracks().forEach((track) => track.stop()) }
    setContext(null)
    setTranscript('')
    clearReplay()
    setLevel(0)
    setPhase('finished')
    setError('El acceso clínico finalizó o no está disponible.')
    void cleanup()
  }, [cleanup, clearReplay])

  useEffect(() => {
    mounted.current = true
    lost.current = false
    let alive = true
    const bc = typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel(`translator-context-${contextId}`)
    channel.current = bc
    bc?.addEventListener('message', (event) => { if (event.data?.type === 'context-lost') revokePage() })
    const load = async () => {
      try {
        const info = await apiRequest<ContextInfo>(`/translator/contexts/${encodeURIComponent(contextId)}`)
        if (!alive) return
        if (!lost.current) { setContext(info); setPhase('idle'); setError('') }
        else revokePage()
      } catch { if (alive) revokePage() }
    }
    void load()
    const poll = window.setInterval(() => { void apiRequest<ContextInfo>(`/translator/contexts/${encodeURIComponent(contextId)}`).catch(revokePage) }, 5000)
    const onPageHide = () => { bc?.postMessage({ type: 'translator-closed' }); revokePage() }
    window.addEventListener('pagehide', onPageHide)
    return () => {
      alive = false
      mounted.current = false
      lost.current = true
      window.clearInterval(poll)
      window.clearTimeout(stopTimer.current)
      window.removeEventListener('pagehide', onPageHide)
      const attempt = startAttempt.current
      if (attempt) { attempt.cancelled = true; attempt.stream?.getTracks().forEach((track) => track.stop()) }
      bc?.postMessage({ type: 'translator-closed' })
      bc?.close()
      if (channel.current === bc) channel.current = null
      clearReplay()
      void cleanup()
    }
  }, [contextId, cleanup, clearReplay, revokePage])

  const updateWaveform = (active: ActiveCall) => {
    const buffer = new Uint8Array(active.analyser.fftSize)
    const tick = () => {
      if (connection.current !== active || active.closed || lost.current) return
      active.analyser.getByteTimeDomainData(buffer)
      const peak = buffer.reduce((max, value) => Math.max(max, Math.abs(value - 128)), 0)
      setLevel(Math.min(100, Math.round(peak * 100 / 128)))
      if (peak > 9 && Date.now() - active.lastActivity > 3000 && active.callId) {
        active.lastActivity = Date.now()
        void apiRequest<null>(`/translator/contexts/${encodeURIComponent(contextId)}/calls/${encodeURIComponent(active.callId)}/activity`, { method: 'POST', body: '{}' }).catch(revokePage)
      }
      active.frame = requestAnimationFrame(tick)
    }
    tick()
  }

  async function start(speaker: 'patient' | 'professional') {
    if (!context || connection.current || startAttempt.current || busy || lost.current || phase !== 'idle' && phase !== 'finished') return
    if (!navigator.mediaDevices?.getUserMedia || typeof RTCPeerConnection === 'undefined' || typeof MediaRecorder === 'undefined' || typeof AudioContext === 'undefined') {
      setError('Este navegador no admite los recursos de audio necesarios para Traductor.')
      return
    }
    const attempt: StartAttempt = { cancelled: false, stream: null }
    stopStarted.current = false
    startAttempt.current = attempt
    setStarting(true); setError(''); setTranscript(''); clearReplay(); setPlaybackDenied(false); setLevel(0); setPhase('requesting')
    let pc: RTCPeerConnection | null = null
    let audioContext: AudioContext | null = null
    let active: ActiveCall | null = null
    try {
      const microphone = await navigator.mediaDevices.getUserMedia({ audio: true })
      attempt.stream = microphone
      if (attempt.cancelled || lost.current || startAttempt.current !== attempt) { microphone.getTracks().forEach((track) => track.stop()); return }
      const audio = audioRef.current
      if (!audio) throw new Error('No se pudo preparar la reproducción de audio.')
      pc = new RTCPeerConnection()
      const remote = new MediaStream()
      audio.autoplay = true
      audio.srcObject = remote
      audioContext = new AudioContext()
      const analyser = audioContext.createAnalyser()
      audioContext.createMediaStreamSource(microphone).connect(analyser)
      const microphoneTrack = microphone.getAudioTracks()[0]
      if (!microphoneTrack) throw new Error('No se detectó un micrófono disponible.')
      microphoneTrack.enabled = false
      pc.addTrack(microphoneTrack, microphone)
      const rtcChannel = pc.createDataChannel('oai-events')
      active = { pc, microphone, remote, recorder: null, chunks: [], callId: '', audio, audioContext, analyser, frame: 0, timer: 0, playbackTimer: 0, channel: rtcChannel, committed: false, responseRequested: false, completed: false, outputStopped: false, finishing: false, recordingStarted: false, lastActivity: 0, closed: false }
      connection.current = active
      setHasCall(true)
      const beginRecording = () => {
        if (active!.closed || active!.recordingStarted || pc!.connectionState !== 'connected' || rtcChannel.readyState !== 'open' || active!.recorder?.state !== 'recording') return
        active!.recordingStarted = true
        microphoneTrack.enabled = true
        setPhase('recording')
        updateWaveform(active!)
      }
      pc.ontrack = (event) => {
        if (active!.closed || lost.current) return
        const incoming = event.streams[0]
        for (const track of incoming?.getTracks() ?? [event.track]) if (!remote.getTracks().some((existing) => existing.id === track.id)) remote.addTrack(track)
        if (remote.getAudioTracks().length && !active!.recorder) {
          try {
            const mimeType = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus'].find((type) => MediaRecorder.isTypeSupported(type))
            const recorder = new MediaRecorder(remote, mimeType ? { mimeType } : undefined)
            active!.recorder = recorder
            recorder.ondataavailable = (dataEvent) => { if (dataEvent.data.size && !active!.closed && !lost.current && connection.current === active) active!.chunks.push(dataEvent.data) }
            recorder.start(250)
            beginRecording()
          } catch { if (mounted.current && !lost.current) setError('No se pudo preparar la reproducción temporal del audio.') }
          void audio.play().catch(() => { if (mounted.current && !lost.current && !active!.closed) setPlaybackDenied(true) })
        }
      }
      rtcChannel.onmessage = (messageEvent) => {
        if (active!.closed || lost.current) return
        let data: RealtimeEvent
        try { data = JSON.parse(messageEvent.data) as RealtimeEvent } catch { return }
        if (data.type === 'input_audio_buffer.committed') {
          active!.committed = true
          if (!active!.responseRequested && phaseRef.current === 'committing') {
            active!.responseRequested = true
            rtcChannel.send(JSON.stringify({ type: 'response.create' }))
            setPhase('generating')
          }
        }
        if (data.type === 'response.output_audio_transcript.delta') setTranscript((current) => current + (data.delta ?? ''))
        if (data.type === 'response.output_audio_transcript.done' && data.transcript) setTranscript(data.transcript)
        if (data.type === 'response.done') {
          if (data.response?.status && data.response.status !== 'completed') { setError('La traducción no pudo completarse. Podés iniciar una nueva intervención.'); void cleanup(); setPhase('finished'); return }
          active!.completed = true
          setPhase(active!.outputStopped ? 'finished' : 'playing')
          if (active!.outputStopped) void finishPlayback(active!)
          else active!.playbackTimer = window.setTimeout(() => { if (connection.current === active && !active!.closed && !active!.outputStopped) { setError('La reproducción no finalizó. Podés volver a iniciar la intervención.'); void cleanup(); setPhase('finished') } }, 15_000)
        }
        if (data.type === 'output_audio_buffer.started') setPhase('playing')
        if (data.type === 'output_audio_buffer.stopped') {
          active!.outputStopped = true
          if (active!.completed) void finishPlayback(active!)
        }
        if (data.type === 'error') { setError('El servicio no pudo procesar esta intervención. Podés intentarlo de nuevo.'); void cleanup(); setPhase('finished') }
      }
      audio.onended = () => { if (active && active.completed && !active.closed) void finishPlayback(active) }
      pc.onconnectionstatechange = () => {
        if (active!.closed || lost.current) return
        if (pc?.connectionState === 'failed' || pc?.connectionState === 'closed') { setError('La conexión se interrumpió. Podés iniciar una nueva intervención.'); void cleanup(); setPhase('finished'); return }
        if (pc?.connectionState === 'connected') beginRecording()
      }
      rtcChannel.onopen = () => beginRecording()
      const offer = await pc.createOffer()
      await pc.setLocalDescription(offer)
      setPhase('connecting')
      const call = await apiRequest<Call>(`/translator/contexts/${encodeURIComponent(contextId)}/calls`, { method: 'POST', body: JSON.stringify({ speaker, sdp_offer: offer.sdp }) })
      active.callId = call.call_id
      if (attempt.cancelled || lost.current || active.closed || connection.current !== active) {
        await apiRequest<null>(`/translator/contexts/${encodeURIComponent(contextId)}/calls/${encodeURIComponent(call.call_id)}/close`, { method: 'POST', body: '{}' }).catch(() => undefined)
        return
      }
      await pc.setRemoteDescription({ type: 'answer', sdp: call.sdp_answer })
      active.timer = window.setTimeout(() => { setError('Se alcanzó el límite de duración de esta intervención.'); void cleanup(); setPhase('finished') }, call.max_session_seconds * 1000)
      await new Promise<void>((resolve, reject) => {
        const deadline = window.setTimeout(() => reject(new Error('No se pudo establecer la conexión.')), 15_000)
        const check = () => {
          if (attempt.cancelled || lost.current || active!.closed) { window.clearTimeout(deadline); reject(new Error('La intervención se canceló.')) }
          else if (rtcChannel.readyState === 'open' && pc!.connectionState === 'connected') { window.clearTimeout(deadline); resolve() }
          else if (pc!.connectionState === 'failed') { window.clearTimeout(deadline); reject(new Error('No se pudo establecer la conexión.')) }
          else stopTimer.current = window.setTimeout(check, 100)
        }
        check()
      })
      if (!remote.getAudioTracks().length) throw new Error('No se recibió el canal de audio de respuesta.')
      if (active.recorder?.state !== 'recording') throw new Error('No se pudo preparar la reproducción de audio.')
      beginRecording()
      if (!active.recordingStarted) throw new Error('No se pudo iniciar la grabación segura de audio.')
    } catch (caught) {
      if (!attempt.cancelled && !lost.current) {
        const name = caught instanceof DOMException ? caught.name : ''
        setError(name === 'NotAllowedError' || name === 'PermissionDeniedError' ? 'Permití el acceso al micrófono en el navegador para usar Traductor.' : caught instanceof Error ? caught.message : 'No se pudo iniciar la intervención.')
        setPhase('finished')
      }
      if (active) await cleanup(Boolean(active.callId))
      else { attempt.stream?.getTracks().forEach((track) => track.stop()); pc?.close(); await audioContext?.close().catch(() => undefined) }
    } finally {
      if (startAttempt.current === attempt) startAttempt.current = null
      if (mounted.current) { setStarting(false); setBusy(false) }
    }
  }

  const phaseRef = useRef(phase)
  phaseRef.current = phase

  async function finishPlayback(active: ActiveCall) {
    if (active.finishing || connection.current !== active || active.closed || lost.current) return
    active.finishing = true
    window.clearTimeout(active.playbackTimer)
    const recorder = active.recorder
    if (recorder?.state === 'recording') {
      await new Promise<void>((resolve) => {
        const timeout = window.setTimeout(resolve, 3000)
        recorder.addEventListener('stop', () => { window.clearTimeout(timeout); resolve() }, { once: true })
        try { recorder.stop() } catch { window.clearTimeout(timeout); resolve() }
      })
    }
    if (connection.current !== active || active.closed || lost.current || !mounted.current) { active.chunks.length = 0; return }
    if (active.chunks.length) {
      const blob = new Blob(active.chunks, { type: recorder?.mimeType || 'audio/webm' })
      if (connection.current === active && !active.closed && !lost.current && mounted.current) {
        const url = URL.createObjectURL(blob)
        replayRef.current = url
        setReplayUrl(url)
      }
    }
    active.chunks.length = 0
    setPhase('finished')
    await cleanup()
  }

  async function stop() {
    const active = connection.current
    if (!active || busy || active.closed || stopStarted.current || phaseRef.current !== 'recording') return
    stopStarted.current = true
    setBusy(true); setPhase('committing'); setError('')
    try {
      active.microphone.getTracks().forEach((track) => { track.enabled = false; track.stop() })
      for (const sender of active.pc.getSenders()) if (sender.track?.kind === 'audio') { await sender.replaceTrack(null).catch(() => undefined); sender.track.stop() }
      await new Promise<void>((resolve, reject) => {
        const timeout = window.setTimeout(() => { active.channel.removeEventListener('message', onMessage); active.channel.removeEventListener('close', onClose); reject(new Error('El servicio no confirmó el audio.')) }, 10_000)
        const onMessage = (event: MessageEvent<string>) => {
          let data: RealtimeEvent
          try { data = JSON.parse(event.data) as RealtimeEvent } catch { return }
          if (data.type === 'input_audio_buffer.committed') { active.channel.removeEventListener('message', onMessage); active.channel.removeEventListener('close', onClose); window.clearTimeout(timeout); resolve() }
          if (data.type === 'error') { active.channel.removeEventListener('message', onMessage); active.channel.removeEventListener('close', onClose); window.clearTimeout(timeout); reject(new Error('El audio no pudo procesarse.')) }
        }
        const onClose = () => { active.channel.removeEventListener('message', onMessage); window.clearTimeout(timeout); reject(new Error('La conexión se cerró antes de confirmar el audio.')) }
        active.channel.addEventListener('message', onMessage)
        active.channel.addEventListener('close', onClose, { once: true })
        if (active.channel.readyState !== 'open' || active.closed || lost.current) { active.channel.removeEventListener('message', onMessage); active.channel.removeEventListener('close', onClose); window.clearTimeout(timeout); reject(new Error('La conexión se cerró antes de confirmar el audio.')); return }
        active.channel.send(JSON.stringify({ type: 'input_audio_buffer.commit' }))
      })
      if (active.closed || lost.current || active.responseRequested) return
      active.committed = true
      active.responseRequested = true
      active.channel.send(JSON.stringify({ type: 'response.create' }))
      setPhase('generating')
    } catch (caught) {
      if (!lost.current && !active.closed && connection.current === active) { setError(caught instanceof Error ? caught.message : 'No se pudo detener la intervención.'); setPhase('finished') }
      await cleanup()
    } finally { if (mounted.current) setBusy(false) }
  }

  async function cancel() {
    const attempt = startAttempt.current
    if (attempt) { attempt.cancelled = true; attempt.stream?.getTracks().forEach((track) => track.stop()) }
    window.clearTimeout(stopTimer.current)
    setBusy(false); setError(''); setTranscript(''); setLevel(0); setPhase('finished'); clearReplay()
    await cleanup()
  }

  useEffect(() => () => { clearReplay() }, [clearReplay])

  const isActive = phase !== 'idle' && phase !== 'finished'
  return <main className="mx-auto min-h-screen w-full max-w-2xl space-y-6 bg-background px-5 py-8 text-foreground sm:px-8"><header><h1 className="text-2xl font-semibold">Traductor</h1><p className="mt-2 text-sm text-muted-foreground">{context ? `${context.patient.display_name} · ${context.patient_language.label} ↔ ${context.professional_language.label}` : phase === 'connecting' ? 'Verificando acceso…' : 'Acceso no disponible'}</p></header><p role="status" aria-live="polite" className="rounded-md border p-3 text-sm">Estado: {phaseLabel(phase)}</p><p className="rounded-md bg-muted p-3 text-sm">El audio se procesa externamente. La calidad de la traducción puede variar y no está garantizada para quechua o aymara.</p>{isActive && <div><p className="mb-1 text-sm">Nivel del micrófono</p><div role="meter" aria-label="Nivel real del micrófono" aria-valuemin={0} aria-valuemax={100} aria-valuenow={level} className="h-3 overflow-hidden rounded bg-muted"><div className="h-full bg-primary transition-[width]" style={{ width: `${level}%` }} /></div></div>}<audio ref={audioRef} controls className={playbackDenied ? 'w-full' : 'sr-only'} aria-label="Audio recibido; controles de reproducción disponibles si la reproducción automática falla" />{error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}<div className="grid gap-3 sm:grid-cols-2"><Button type="button" className="min-h-12 flex-col" disabled={!context || busy || starting || hasCall || isActive} onClick={() => void start('patient')}><span>Habla el paciente</span><span className="text-xs font-normal">{context?.patient_language.label ?? 'Idioma del paciente'} → Castellano</span></Button><Button type="button" variant="outline" className="min-h-12 flex-col" disabled={!context || busy || starting || hasCall || isActive} onClick={() => void start('professional')}><span>Habla el profesional</span><span className="text-xs font-normal">Castellano → {context?.patient_language.label ?? 'idioma del paciente'}</span></Button></div><div className="flex flex-wrap gap-3"><Button type="button" variant="destructive" className="min-h-12" disabled={phase !== 'recording' || busy} onClick={() => void stop()}>Detener y traducir</Button><Button type="button" variant="outline" className="min-h-12" disabled={!hasCall && !starting} onClick={() => void cancel()}>Cancelar intervención</Button>{replayUrl && <audio controls src={replayUrl} aria-label="Reproducir traducción de audio" />}</div>{playbackDenied && <p role="status">La reproducción automática fue bloqueada. Usá los controles de audio disponibles.</p>}{transcript && <p className="rounded-md border p-3" aria-live="polite">{transcript}</p>}</main>
}

function phaseLabel(phase: Phase) {
  const labels: Record<Phase, string> = { idle: 'Listo para iniciar', requesting: 'Solicitando micrófono…', connecting: 'Conectando…', recording: 'Conectado; grabando', committing: 'Enviando audio…', generating: 'Generando traducción…', playing: 'Reproduciendo traducción…', finished: 'Intervención finalizada' }
  return labels[phase]
}
