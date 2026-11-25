import { useEffect, useRef, useState } from 'react'
import './App.css'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  createPcmCapture,
  describeCaptureError,
  flushPcmCapture,
  releasePcmCapture,
} from '@/features/transcription/audio'
import {
  createTranscriptionStream,
  translateText,
  type TranscriptionEvent,
  type TranscriptionStream,
} from '@/features/transcription/api'
import {
  SOURCE_LANGUAGE_OPTIONS,
  type CaptureStatus,
  type PcmCapture,
  type SourceLanguage,
} from '@/features/transcription/types'
import { useRecordingStore } from '@/stores/recording-store'

function App() {
  const captureRef = useRef<PcmCapture | null>(null)
  const mediaStreamRef = useRef<MediaStream | null>(null)
  const streamRef = useRef<TranscriptionStream | null>(null)
  const requestRef = useRef(0)
  const [manualText, setManualText] = useState('')
  const {
    status,
    sourceLanguage,
    sourceText,
    translatedText,
    error,
    message,
    setStatus,
    setSourceLanguage,
    setSourceText,
    setTranslatedText,
    setError,
    setMessage,
  } = useRecordingStore()

  const releaseCapture = () => {
    const capture = captureRef.current
    captureRef.current = null
    releasePcmCapture(capture)
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop())
    mediaStreamRef.current = null
    return capture
  }

  const requestTranslation = (
    text: string,
    language: SourceLanguage,
    request: number,
    successMessage = 'Transcripción y traducción completadas.',
    modelMetadata: Record<string, unknown> = { workflow: 'live-asr' },
  ) => {
    if (!text.trim()) {
      setStatus('success')
      setMessage('No se recibió texto para traducir.')
      return
    }
    setStatus('processing')
    setMessage('Traduciendo al español…')
    void translateText(text, language, modelMetadata)
      .then((result) => {
        if (requestRef.current !== request) return
        setTranslatedText(result.translatedText)
        setStatus('success')
        setMessage(successMessage)
      })
      .catch((translationError: unknown) => {
        if (requestRef.current !== request) return
        setStatus('error')
        setError(
          translationError instanceof Error
            ? `No se pudo traducir el texto: ${translationError.message}`
            : 'No se pudo traducir el texto.',
        )
      })
  }

  const handleStreamEvent = (event: TranscriptionEvent, request: number) => {
    if (requestRef.current !== request) return
    if (event.type === 'asr_loading') {
      setStatus('processing')
      setMessage('Cargando el modelo de reconocimiento…')
      return
    }
    if (event.type === 'audio_ready') {
      setStatus('recording')
      setMessage('Grabando audio. La transcripción aparecerá mientras habla.')
      return
    }
    if (event.type === 'transcript' && typeof event.text === 'string') {
      const text = event.text
      setSourceText((current) => current ? `${current} ${text}` : text)
      setMessage('Transcripción recibida.')
      return
    }
    if (event.type === 'audio_stopped') {
      streamRef.current?.close()
      streamRef.current = null
      requestTranslation(
        useRecordingStore.getState().sourceText,
        sourceLanguage,
        request,
      )
      return
    }
    if (event.type === 'error' || event.type === 'asr_error') {
      const detail = typeof event.message === 'string'
        ? event.message
        : 'El servicio de transcripción no pudo procesar el audio.'
      releaseCapture()
      streamRef.current?.close()
      streamRef.current = null
      setStatus('error')
      setError(detail)
    }
  }

  const translateManualText = () => {
    const text = manualText.trim()
    if (!text || isBusyOrRecording(status)) return
    const request = requestRef.current + 1
    requestRef.current = request
    setError(null)
    setSourceText(text)
    setTranslatedText('')
    requestTranslation(
      text,
      sourceLanguage,
      request,
      'Traducción de texto completada.',
      { workflow: 'manual-text' },
    )
  }

  const stopCapture = () => {
    const capture = captureRef.current
    if (!capture) return
    flushPcmCapture(capture)
    releaseCapture()
    streamRef.current?.stop()
    setStatus('processing')
    setMessage('Procesando los últimos fragmentos de audio…')
  }

  const startCapture = async () => {
    if (captureRef.current || ['requesting', 'connecting', 'processing'].includes(status)) {
      return
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setStatus('error')
      setError('Este navegador no admite el acceso al micrófono necesario para la captura.')
      return
    }

    const request = requestRef.current + 1
    requestRef.current = request
    setStatus('requesting')
    setError(null)
    setMessage(null)
    setSourceText('')
    setTranslatedText('')

    let mediaStream: MediaStream
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (captureError) {
      setStatus('error')
      setError(describeCaptureError(captureError))
      return
    }
    if (requestRef.current !== request) {
      mediaStream.getTracks().forEach((track) => track.stop())
      return
    }

    setStatus('connecting')
    const stream = createTranscriptionStream(sourceLanguage, {
      onEvent: (event) => handleStreamEvent(event, request),
      onError: (streamError) => {
        if (requestRef.current !== request) return
        releaseCapture()
        streamRef.current = null
        setStatus('error')
        setError(streamError)
      },
    })
    streamRef.current = stream
    mediaStreamRef.current = mediaStream

    try {
      await stream.ready
      if (requestRef.current !== request) {
        stream.close()
        mediaStream.getTracks().forEach((track) => track.stop())
        return
      }
      const capture = createPcmCapture(mediaStream, (pcm) => stream.sendAudio(pcm))
      captureRef.current = capture
      setStatus('recording')
      setMessage('Grabando audio. La transcripción aparecerá mientras habla.')
    } catch (streamError) {
      mediaStream.getTracks().forEach((track) => track.stop())
      stream.close()
      streamRef.current = null
      setStatus('error')
      setError(streamError instanceof Error ? streamError.message : 'No se pudo iniciar la transcripción.')
    }
  }

  useEffect(() => () => {
    requestRef.current += 1
    releaseCapture()
    streamRef.current?.close()
    streamRef.current = null
  }, [])

  const statusLabels: Record<CaptureStatus, string> = {
    inactive: 'Inactiva',
    requesting: 'Solicitando permiso…',
    connecting: 'Conectando',
    recording: 'Grabando',
    processing: 'Procesando',
    success: 'Completada',
    error: 'Error',
  }
  const isRecording = status === 'recording'
  const isBusy = ['requesting', 'connecting', 'processing'].includes(status)
  const isBusyOrRecording = (currentStatus: CaptureStatus) =>
    ['requesting', 'connecting', 'processing', 'recording'].includes(currentStatus)

  return (
    <main className="app-shell">
      <header className="hero">
        <p className="eyebrow">LINGAIA · FUNDACIÓN</p>
        <h1>Transcripción de voz en vivo</h1>
        <p className="intro">Hable y reciba la transcripción mientras el servicio procesa el audio de forma segura.</p>
      </header>

      <section className="panel" aria-labelledby="languages-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">CONFIGURACIÓN</p>
            <h2 id="languages-title">Idioma de origen</h2>
          </div>
          <span className={`status capture-status-${status}`} aria-live="polite">
            <span className="status-dot" aria-hidden="true" />
            {statusLabels[status]}
          </span>
        </div>
        <Select
          value={sourceLanguage}
          onValueChange={(value) => {
            const selected = SOURCE_LANGUAGE_OPTIONS.find((option) => option.code === value)
            if (selected?.status === 'supported') {
              setSourceLanguage(selected.code as SourceLanguage)
            }
          }}
          disabled={isRecording || isBusy}
        >
          <SelectTrigger id="source-language" className="!h-10 w-full">
            <SelectValue placeholder="Seleccioná el idioma" />
          </SelectTrigger>
          <SelectContent>
            {SOURCE_LANGUAGE_OPTIONS.map((option) => (
              <SelectItem key={option.code} value={option.code} disabled={option.status === 'unsupported'}>
                {option.label} ({option.code}){option.status === 'unsupported' ? ' · modelo no disponible' : ''}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </section>

      <section className="panel manual-panel" aria-labelledby="manual-title">
        <p className="eyebrow">PRUEBA DE TRADUCCIÓN</p>
        <h2 id="manual-title">Escribí el texto de origen</h2>
        <p className="protocol-note">
          Probá la traducción sin usar el micrófono ni el reconocimiento de voz.
        </p>
        <label className="field-label" htmlFor="manual-source-text">Texto en idioma de origen</label>
        <textarea
          id="manual-source-text"
          className="manual-textarea"
          value={manualText}
          onChange={(event) => setManualText(event.target.value)}
          placeholder="Escribí una frase en Quechua o Aymara…"
          disabled={isBusyOrRecording(status)}
          rows={4}
        />
        <button
          type="button"
          className="capture-button"
          onClick={translateManualText}
          disabled={!manualText.trim() || isBusyOrRecording(status)}
        >
          Traducir texto
        </button>
      </section>

      <section className="panel capture-panel" aria-labelledby="capture-title">
        <p className="eyebrow">CAPTURA Y RECONOCIMIENTO</p>
        <h2 id="capture-title">Audio en tiempo real</h2>
        <p className="protocol-note">
          El navegador envía fragmentos PCM mono de 16 kHz mediante un WebSocket autenticado.
        </p>
        <button
          type="button"
          className="capture-button"
          onClick={isRecording ? stopCapture : startCapture}
          disabled={isBusy}
          aria-label={isRecording ? 'Detener grabación' : 'Iniciar grabación'}
        >
          {isRecording ? 'Detener y procesar' : 'Grabar en vivo'}
        </button>
        {message && <p className="capture-message" role="status">{message}</p>}
        {error && <p className="error-message" role="alert">{error}</p>}
        <div className="result-grid" aria-live="polite" aria-atomic="true">
          <div className="transcript-box">
            <span className="field-label">Original</span>
            <p className={sourceText ? 'transcript-text' : 'transcript-text transcript-placeholder'}>
              {sourceText || 'El texto original aparecerá mientras se procesa la grabación.'}
            </p>
          </div>
          <div className="transcript-box">
            <span className="field-label">Traducción al español</span>
            <p className={translatedText ? 'transcript-text' : 'transcript-text transcript-placeholder'}>
              {translatedText || 'La traducción aparecerá cuando termine la transcripción.'}
            </p>
          </div>
        </div>
      </section>

      <footer><p>La conexión se cierra al detener la grabación o cuando finaliza el procesamiento.</p></footer>
    </main>
  )
}

export default App
