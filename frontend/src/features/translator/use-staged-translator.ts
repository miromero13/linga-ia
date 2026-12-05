import { useCallback, useEffect, useRef, useState } from 'react'
import { apiRequest } from '@/lib/api-client'
import { base64ToBlob, blobToBase64, MAX_AUDIO_BYTES, supportedRecordingMimeType } from './staged-audio'

type Speaker = 'patient' | 'professional'
type Turn = { turn_id: string; max_recording_seconds: number; max_audio_bytes: number }
type Result = { source_transcript: string; translated_text: string; audio_base64: string; audio_mime_type: 'audio/mpeg' }
type Active = { generation: number; controller: AbortController; turnId: string; stream?: MediaStream; recorder?: MediaRecorder; chunks: Blob[]; timer: number; heartbeat: number; cancelled: boolean }

export function useStagedTranslator(contextId: string, onReplayUrl: (url: string) => void, onPlaybackDenied: () => void) {
  const [phase, setPhase] = useState<'idle' | 'requesting' | 'recording' | 'processing' | 'playing' | 'finished'>('idle')
  const [error, setError] = useState('')
  const [sourceTranscript, setSourceTranscript] = useState('')
  const [translatedText, setTranslatedText] = useState('')
  const [starting, setStarting] = useState(false)
  const [busy, setBusy] = useState(false)
  const activeRef = useRef<Active | null>(null)
  const generationRef = useRef(0)
  const mountedRef = useRef(false)
  const currentContext = useRef(contextId)
  currentContext.current = contextId

  const release = useCallback((active: Active) => {
    window.clearTimeout(active.timer)
    window.clearInterval(active.heartbeat)
    try { if (active.recorder?.state === 'recording') active.recorder.stop() } catch { /* Recorder may already be stopped. */ }
    active.chunks.length = 0
    active.stream?.getTracks().forEach((track) => track.stop())
    active.stream = undefined
  }, [])

  const cancel = useCallback(async (showError = false) => {
    const active = activeRef.current
    generationRef.current += 1
    if (!active) { if (mountedRef.current) { setBusy(false); setStarting(false); setPhase('finished') }; return }
    active.cancelled = true
    active.controller.abort()
    activeRef.current = null
    release(active)
    if (mountedRef.current) { setBusy(false); setStarting(false); setPhase('finished'); if (showError) setError('La intervención se canceló.') }
    if (active.turnId) void apiRequest(`/translator/contexts/${encodeURIComponent(contextId)}/turns/${encodeURIComponent(active.turnId)}/cancel`, { method: 'POST', body: '{}' }).catch(() => undefined)
  }, [contextId, release])

  useEffect(() => {
    mountedRef.current = true
    return () => { mountedRef.current = false; void cancel() }
  }, [cancel])
  useEffect(() => { void cancel() }, [contextId, cancel])

  const start = useCallback(async (speaker: Speaker) => {
    if (activeRef.current || !contextId) return
    const selectedMimeType = supportedRecordingMimeType()
    if (!navigator.mediaDevices?.getUserMedia || !selectedMimeType) { setError('Este navegador no admite grabación de audio.'); setPhase('finished'); return }
    const mimeType: string = selectedMimeType
    const active: Active = { generation: ++generationRef.current, controller: new AbortController(), turnId: '', chunks: [], timer: 0, heartbeat: 0, cancelled: false }
    activeRef.current = active
    setError(''); setSourceTranscript(''); setTranslatedText(''); setStarting(true); setPhase('requesting')
    const current = () => activeRef.current === active && !active.cancelled && active.generation === generationRef.current && currentContext.current === contextId
    const cancelTurn = (turnId: string) => void apiRequest(`/translator/contexts/${encodeURIComponent(contextId)}/turns/${encodeURIComponent(turnId)}/cancel`, { method: 'POST', body: '{}' }).catch(() => undefined)
    try {
      const turn = await apiRequest<Turn>(`/translator/contexts/${encodeURIComponent(contextId)}/turns`, { method: 'POST', body: '{}', signal: active.controller.signal })
      active.turnId = turn.turn_id
      if (!current()) { cancelTurn(turn.turn_id); return }
      active.stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (!current()) { active.stream.getTracks().forEach((track) => track.stop()); active.stream = undefined; cancelTurn(turn.turn_id); return }
      const recorder = new MediaRecorder(active.stream, { mimeType })
      active.recorder = recorder
      recorder.ondataavailable = (event) => {
        if (!current() || !event.data.size) return
        const size = active.chunks.reduce((sum, chunk) => sum + chunk.size, 0) + event.data.size
        if (size > Math.min(turn.max_audio_bytes, MAX_AUDIO_BYTES)) { void cancel(); setError('La grabación superó el límite de 5 MiB y se descartó.'); return }
        active.chunks.push(event.data)
      }
      recorder.onerror = () => { if (current()) { void cancel(); setError('No se pudo grabar el audio.'); setPhase('finished') } }
      recorder.onstop = () => { if (current()) void process() }
      function process() {
        if (!current()) return
        active.stream?.getTracks().forEach((track) => track.stop())
        active.stream = undefined
        setPhase('processing'); setBusy(true)
        void (async () => {
          try {
            const blob = new Blob(active.chunks, { type: recorder.mimeType || mimeType })
            active.chunks.length = 0
            if (!blob.size || blob.size > Math.min(turn.max_audio_bytes, MAX_AUDIO_BYTES)) throw new Error('La grabación está vacía o supera el límite de 5 MiB.')
            const audioBase64 = await blobToBase64(blob)
            if (!current()) return
            const result = await apiRequest<Result>(`/translator/contexts/${encodeURIComponent(contextId)}/turns/${encodeURIComponent(turn.turn_id)}/process`, { method: 'POST', body: JSON.stringify({ speaker, audio_base64: audioBase64, audio_mime_type: blob.type.split(';')[0] }), signal: active.controller.signal })
            if (!current()) return
            setSourceTranscript(result.source_transcript); setTranslatedText(result.translated_text)
            const url = URL.createObjectURL(base64ToBlob(result.audio_base64, result.audio_mime_type))
            onReplayUrl(url)
            setPhase('playing')
            const player = document.querySelector<HTMLAudioElement>('[data-translator-player]')
            if (player) { player.src = url; void player.play().catch(onPlaybackDenied) }
            setPhase('finished')
          } catch (caught) {
            if (current() && !active.controller.signal.aborted) { cancelTurn(turn.turn_id); setError(caught instanceof Error ? caught.message : 'No se pudo traducir la intervención.'); setPhase('finished') }
          } finally {
            window.clearInterval(active.heartbeat)
            if (activeRef.current === active) { activeRef.current = null; release(active); if (mountedRef.current) setBusy(false) }
          }
        })()
      }
      recorder.start(250)
      setStarting(false); setPhase('recording')
      active.heartbeat = window.setInterval(() => { if (current()) void apiRequest(`/translator/contexts/${encodeURIComponent(contextId)}/turns/${encodeURIComponent(turn.turn_id)}/activity`, { method: 'POST', body: '{}' }).catch(() => { void cancel(); setError('Se perdió la conexión con Traductor.') }) }, 10_000)
      active.timer = window.setTimeout(() => { if (current()) stop() }, Math.min(turn.max_recording_seconds, 60) * 1000)
    } catch (caught) {
      if (active.turnId) cancelTurn(active.turnId)
      if (current() && !active.controller.signal.aborted) {
        const name = caught instanceof DOMException ? caught.name : ''
        setError(name === 'NotAllowedError' || name === 'PermissionDeniedError' ? 'Permití el acceso al micrófono en el navegador para usar Traductor.' : caught instanceof Error ? caught.message : 'No se pudo iniciar la intervención.')
        setPhase('finished')
      }
      if (activeRef.current === active) { activeRef.current = null; release(active) }
    } finally { if (mountedRef.current && activeRef.current === active) setStarting(false) }
  // stop is defined below as a stable callback through a ref to avoid a cyclic callback dependency.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contextId, onPlaybackDenied, onReplayUrl, release, cancel])

  const stop = useCallback(() => {
    const active = activeRef.current
    if (!active || active.recorder?.state !== 'recording') return
    window.clearTimeout(active.timer)
    active.stream?.getTracks().forEach((track) => track.stop())
    active.stream = undefined
    active.recorder.stop()
  }, [])

  return { phase, error, sourceTranscript, translatedText, starting, busy, start, stop, cancel }
}
