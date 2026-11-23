import { useEffect, useRef, useState } from 'react'
import './App.css'
import { transcribePcm } from '@/features/transcription/api'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  createPcmCapture,
  describeCaptureError,
  pcmToBytes,
  releasePcmCapture,
} from '@/features/transcription/audio'
import type { PcmCapture, CaptureStatus, SourceLanguage } from '@/features/transcription/types'

function App() {
  const captureRef = useRef<PcmCapture | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const requestRef = useRef(0)
  const [captureStatus, setCaptureStatus] = useState<CaptureStatus>('inactive')
  const [sourceLanguage, setSourceLanguage] = useState<SourceLanguage>('quy')
  const [sourceText, setSourceText] = useState('')
  // const [translation, setTranslation] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [captureMessage, setCaptureMessage] = useState<string | null>(null)

  const releaseCapture = () => {
    const capture = captureRef.current
    captureRef.current = null
    releasePcmCapture(capture)
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    return capture
  }

  const stopCapture = () => {
    const capture = releaseCapture()
    if (!capture) {
      return
    }

    const pcm = pcmToBytes(capture.pcmSamples)
    if (pcm.byteLength === 0) {
      setCaptureStatus('error')
      setError('No se capturó audio. Vuelva a intentarlo.')
      return
    }

    const request = requestRef.current
    setCaptureStatus('transcribing')
    setCaptureMessage('Audio completo recibido localmente. Transcribiendo…')
    void transcribePcm(pcm, sourceLanguage)
      .then((result) => {
        if (requestRef.current !== request) return
        setSourceText(result.sourceText)
        // setTranslation(result.translation)
        setCaptureStatus('inactive')
        setCaptureMessage('Transcripción completada.')
      })
      .catch((transcriptionError: unknown) => {
        if (requestRef.current !== request) return
        setCaptureStatus('error')
        setError(
          transcriptionError instanceof Error
            ? `No se pudo transcribir el audio: ${transcriptionError.message}`
            : 'No se pudo transcribir el audio.',
        )
      })
  }

  const startCapture = async () => {
    if (captureRef.current || captureStatus === 'requesting' || captureStatus === 'transcribing') {
      return
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setCaptureStatus('error')
      setError('Este navegador no admite el acceso al micrófono necesario para la captura.')
      return
    }

    const request = requestRef.current + 1
    requestRef.current = request
    setCaptureStatus('requesting')
    setError(null)
    setCaptureMessage(null)
    setSourceText('')
    // setTranslation(null)

    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (captureError) {
      setCaptureStatus('error')
      setError(describeCaptureError(captureError))
      return
    }
    if (requestRef.current !== request) {
      stream.getTracks().forEach((track) => track.stop())
      return
    }

    try {
      const capture = createPcmCapture(stream)
      captureRef.current = capture
      streamRef.current = stream
      setCaptureStatus('recording')
      setCaptureMessage('Grabando audio. Presione detener para transcribir la grabación completa.')
    } catch (captureError) {
      stream.getTracks().forEach((track) => track.stop())
      setCaptureStatus('error')
      setError(describeCaptureError(captureError))
    }
  }

  useEffect(() => () => {
    requestRef.current += 1
    releaseCapture()
  }, [])

  const isRecording = captureStatus === 'recording' || captureStatus === 'requesting'
  const statusLabels: Record<CaptureStatus, string> = {
    inactive: 'Inactiva',
    requesting: 'Solicitando permiso…',
    recording: 'Grabando',
    transcribing: 'Transcribiendo',
    error: 'Error de captura',
  }

  return (
    <main className="app-shell">
      <header className="hero">
        <p className="eyebrow">LINGAIA · FUNDACIÓN</p>
        <h1>Grabación y transcripción de voz</h1>
        <p className="intro">Grabe una frase completa y reciba su transcripción una vez detenido el micrófono.</p>
      </header>

      <section className="panel" aria-labelledby="languages-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">CONFIGURACIÓN</p>
            <h2 id="languages-title">Idioma de origen</h2>
          </div>
          <span className={`status capture-status-${captureStatus}`} aria-live="polite">
            <span className="status-dot" aria-hidden="true" />
            {statusLabels[captureStatus]}
          </span>
        </div>
        <Select
          value={sourceLanguage}
          onValueChange={(value) => setSourceLanguage(value as SourceLanguage)}
          disabled={isRecording || captureStatus === 'transcribing'}
        >
          <SelectTrigger id="source-language" className="!h-10 w-full">
            <SelectValue placeholder="Seleccioná el idioma" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="quy">Quechua (quy)</SelectItem>
            <SelectItem value="ayr">Aymara (ayr)</SelectItem>
          </SelectContent>
        </Select>
      </section>

      <section className="panel capture-panel" aria-labelledby="capture-title">
        <p className="eyebrow">CAPTURA Y RECONOCIMIENTO</p>
        <h2 id="capture-title">Audio completo</h2>
        <p className="protocol-note">
          El audio se captura como PCM mono de 16 kHz y se envía completo al detener la grabación.
        </p>
        <button
          type="button"
          className="capture-button"
          onClick={isRecording ? stopCapture : startCapture}
          disabled={captureStatus === 'requesting' || captureStatus === 'transcribing'}
          aria-label={isRecording ? 'Detener grabación' : 'Iniciar grabación'}
        >
          {isRecording ? 'Detener y transcribir' : 'Grabar'}
        </button>
        {captureMessage && <p className="capture-message" role="status">{captureMessage}</p>}
        {error && <p className="error-message" role="alert">{error}</p>}
        <div className="result-grid" aria-live="polite" aria-atomic="true">
          <div className="transcript-box">
            <span className="field-label">Original</span>
            <p className={sourceText ? 'transcript-text' : 'transcript-text transcript-placeholder'}>
              {sourceText || 'El texto original aparecerá después de detener la grabación.'}
            </p>
          </div>
          {/* Se conserva el panel anterior como referencia, pero la aplicación muestra solo ASR.
          <div className="transcript-box">
            <span className="field-label">Traducción al español</span>
            <p className={translation ? 'transcript-text' : 'transcript-text transcript-placeholder'}>
              {translation || 'La traducción al español aún no está disponible.'}
            </p>
          </div>
          */}
        </div>
      </section>

      <footer><p>El procesamiento puede tardar unos segundos después de detener la grabación.</p></footer>
    </main>
  )
}

export default App
