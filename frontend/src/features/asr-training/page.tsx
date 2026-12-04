import { useEffect, useRef, useState } from 'react'
import { AccessDenied } from '@/features/auth/guards'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { columns, downloadTemplate, parseAsrWorkbook } from './workbook'
import type { AsrRow } from './workbook'

const card = 'space-y-4 rounded-xl border border-border bg-card p-5 sm:p-6'
const input = 'block w-full rounded-md border border-input bg-background p-2 text-sm focus-visible:outline-ring'
type Metrics = { wer: number; cer: number; total: number; examples: { id: string; reference: string; text: string }[] } | null
type Evaluation = { version: number; dataset: { recordings: number; seconds: number; speakers: number; split_mode: string; train: number; validation: number; test: number }; selected_epoch: number | null; phase: string; baseline: { validation: Metrics; test: Metrics }; candidate: { validation: Metrics; test: Metrics }; activation: { accepted: boolean; reason: string } | null }
type Job = { id: string; status: 'queued' | 'training' | 'completed' | 'failed'; progress: number; epoch: number; loss: number | null; base_model: string; rows: number; error: string | null; evaluation: Evaluation | null; activated: boolean | null; activation_reason: string | null }
type Status = { job: Job | null; active_model: { id: string; base_model: string } | null }
type Transcription = { text: string; model_id: string; trained: boolean }
const busy = (job: Job | null) => job?.status === 'queued' || job?.status === 'training'
const message = (error: unknown) => error instanceof Error ? error.message : 'No se pudo completar la solicitud.'

export function AsrTrainingPage() {
  const user = useAuthStore(state => state.user)
  if (!user?.roles.includes('Administrator')) return <AccessDenied />
  return <Workspace />
}

function Workspace() {
  const [rows, setRows] = useState<AsrRow[]>([])
  const [excelName, setExcelName] = useState('')
  const [zip, setZip] = useState<File | null>(null)
  const [job, setJob] = useState<Job | null>(null)
  const [activeModel, setActive] = useState<Status['active_model']>(null)
  const [statusError, setStatusError] = useState('')
  const [error, setError] = useState('')
  const [action, setAction] = useState('')
  const [loading, setLoading] = useState(true)
  const [refreshNonce, setRefreshNonce] = useState(0)
  const [audio, setAudio] = useState<File | null>(null)
  const [expected, setExpected] = useState('')
  const [result, setResult] = useState<Transcription | null>(null)
  const [testError, setTestError] = useState('')
  const generation = useRef(0)
  const fileGeneration = useRef(0)
  const operation = useRef(false)

  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout> | undefined
    let controller: AbortController | undefined
    const poll = async () => {
      controller = new AbortController()
      const current = generation.current
      try {
        const data = await apiRequest<Status>('/asr-training', { signal: controller.signal })
        if (disposed || current !== generation.current) return
        setJob(data.job)
        setActive(data.active_model)
        setStatusError('')
        setLoading(false)
        if (busy(data.job)) timer = setTimeout(poll, 1500)
      } catch (error) {
        if (!disposed && current === generation.current && !(error instanceof DOMException && error.name === 'AbortError')) {
          setStatusError(message(error))
          setLoading(false)
        }
      }
    }
    void poll()
    return () => { disposed = true; if (timer) clearTimeout(timer); controller?.abort() }
  }, [job?.id, refreshNonce])

  async function loadExcel(file?: File) {
    const current = ++fileGeneration.current
    setRows([])
    setExcelName('')
    setError('')
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.xls') || file.size > 2 * 1024 * 1024) {
      setError('Usá Excel 2003 XML .xls (máximo 2 MiB).')
      return
    }
    try {
      const parsed = parseAsrWorkbook(await file.text())
      if (current !== fileGeneration.current) return
      setRows(parsed)
      setExcelName(file.name)
    } catch (error) {
      if (current === fileGeneration.current) setError(message(error))
    }
  }

  function selectZip(file?: File) {
    setZip(null)
    setError('')
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.zip') || file.size > 64 * 1024 * 1024) {
      setError('Seleccioná un ZIP de hasta 64 MiB.')
      return
    }
    setZip(file)
  }

  async function train() {
    if (rows.length < 3 || !zip || operation.current || loading || busy(job)) return
    operation.current = true
    generation.current++
    setError('')
    setAction('Creando dataset…')
    try {
      const created = await apiRequest<{ id: string }>('/asr-training/datasets', { method: 'POST', body: JSON.stringify({ rows }) })
      setAction('Subiendo y validando audios…')
      await apiRequest(`/asr-training/datasets/${encodeURIComponent(created.id)}/audio`, {
        method: 'PUT', body: zip, headers: { 'Content-Type': 'application/zip' },
      })
      setAction('Iniciando Whisper…')
      const next = await apiRequest<Job>('/asr-training/jobs', { method: 'POST', body: JSON.stringify({ dataset_id: created.id }) })
      setJob(next)
    } catch (error) {
      setError(message(error))
    } finally {
      operation.current = false
      setAction('')
      setRefreshNonce(value => value + 1)
    }
  }

  async function transcribe() {
    if (!audio || audio.size > 1024 * 1024 || operation.current) return
    operation.current = true
    setAction('Transcribiendo…')
    setTestError('')
    setResult(null)
    try {
      setResult(await apiRequest<Transcription>('/asr-training/test', {
        method: 'POST', body: audio, headers: { 'Content-Type': 'audio/wav' },
      }))
    } catch (error) {
      setTestError(message(error))
    } finally {
      operation.current = false
      setAction('')
    }
  }

  return <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-8 text-foreground sm:px-8">
    <header className="space-y-2">
      <p className="text-sm text-muted-foreground">Administración / Reconocimiento de voz</p>
      <h1 className="text-2xl font-semibold tracking-tight">Entrenamiento de voz</h1>
      <p className="max-w-3xl text-sm text-muted-foreground">Entrená reconocimiento de voz en quechua. El Excel contiene transcripciones; el ZIP debe incluir las grabaciones WAV reales. Este entrenamiento no es el traductor de texto.</p>
    </header>
    <Tabs defaultValue="training" className="gap-6">
      <TabsList className="h-11 w-full sm:w-fit" aria-label="Herramientas de reconocimiento de voz">
        <TabsTrigger value="training">Entrenamiento</TabsTrigger>
        <TabsTrigger value="tester">Probador</TabsTrigger>
      </TabsList>
      <TabsContent value="training" className="space-y-5">
        <section className={card}>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div><h2 className="text-lg font-semibold">1. Excel de grabaciones</h2><p className="mt-2 text-sm text-muted-foreground">Una fila por audio: {columns.join(', ')}. speaker_id es opcional y usa speaker_01 si falta. No hace falta traducción al español.</p></div>
            <Button variant="outline" onClick={downloadTemplate}>Descargar plantilla Excel</Button>
          </div>
          <p className="text-sm text-muted-foreground">Excel 2003 XML (.xls), hasta 2 MiB y 1.000 filas. La plantilla contiene una fila de ejemplo; agregá al menos tres grabaciones reales distintas.</p>
          <label className="block space-y-2"><span>Archivo Excel</span><input className={input} type="file" accept=".xls" disabled={!!action} onChange={event => void loadExcel(event.target.files?.[0])} /></label>
          {excelName && <p role="status">{rows.length} filas listas · {excelName}</p>}
        </section>
        <section className={card}>
          <h2 className="text-lg font-semibold">2. Audios WAV</h2>
          <p className="text-sm text-muted-foreground">ZIP hasta 64 MiB, con rutas que coincidan exactamente con audio_path. WAV mono PCM16, 16 kHz, entre 0,25 y 30 segundos. Las copias del mismo audio se rechazan, aunque tengan otro nombre.</p>
          <label className="block space-y-2"><span>Archivo ZIP</span><input className={input} type="file" accept=".zip,application/zip" disabled={!!action} onChange={event => selectZip(event.target.files?.[0])} /></label>
          {zip && <p>{zip.name} · {(zip.size / 1048576).toFixed(1)} MiB</p>}
        </section>
        <section className={card}>
          <h2 className="text-lg font-semibold">3. Entrenamiento y evaluación</h2>
          <p className="text-sm text-muted-foreground">Cada ejecución parte de Whisper base, no del modelo anterior. Entrena hasta 5 épocas por defecto y elige por WER/CER de validación. Solo activa un modelo que mejore la prueba sin retroceder en validación; puede tardar varios minutos.</p>
          <p className="text-sm text-muted-foreground">Podés usar una sola persona. Se separan grabaciones para entrenamiento, validación y prueba, no hablantes: el resultado no demuestra precisión con voces nuevas.</p>
          <Button disabled={rows.length < 3 || !zip || !!action || loading || busy(job)} onClick={() => void train()}>{action || (busy(job) ? 'Entrenamiento en curso…' : 'Iniciar entrenamiento')}</Button>
          <Button variant="outline" disabled={!!action || loading} onClick={() => { generation.current++; setLoading(true); setRefreshNonce(value => value + 1) }}>Actualizar estado</Button>
          {loading && <p role="status">Consultando estado del entrenamiento…</p>}
          {statusError && <p role="alert">No se pudo consultar el estado: {statusError}</p>}
          {error && <p role="alert" className="text-destructive">{error}</p>}
          {job && <div className="space-y-3">
            <p role="status">Trabajo {job.id}: {job.status} · {job.progress}% · época {job.epoch}</p>
            {job.status === 'failed' && <p role="alert">Entrenamiento fallido: {job.error ?? 'Error desconocido'}</p>}
            {job.status === 'completed' && <p role="status">{job.activated ? 'Modelo nuevo activado' : `Modelo anterior conservado: ${job.activation_reason ?? 'sin mejora suficiente'}`}</p>}
            {job.evaluation && <EvaluationView evaluation={job.evaluation} />}
          </div>}
        </section>
      </TabsContent>
      <TabsContent value="tester">
        <section className={card}>
          <h2 className="text-lg font-semibold">Probador de audio</h2>
          <p className="text-sm text-muted-foreground">{activeModel ? `Modelo activo: ${activeModel.id} (base ${activeModel.base_model}).` : 'No hay modelo entrenado activo; se usará Whisper base.'} WAV hasta 1 MiB y 30 segundos. La primera transcripción puede cargar el modelo.</p>
          <label className="block space-y-2"><span>Grabación WAV</span><input className={input} type="file" accept="audio/wav,.wav" disabled={!!action} onChange={event => {
            const selected = event.target.files?.[0]
            setResult(null); setTestError(''); setAudio(null)
            if (selected && (!selected.name.toLowerCase().endsWith('.wav') || selected.size > 1024 * 1024)) setTestError('Seleccioná un WAV de hasta 1 MiB.')
            else setAudio(selected ?? null)
          }} /></label>
          <label className="block space-y-2"><span>Transcripción esperada (opcional, para comparar)</span><input className={input} value={expected} onChange={event => setExpected(event.target.value)} /></label>
          <Button disabled={!audio || !!action} onClick={() => void transcribe()}>{action || 'Transcribir'}</Button>
          {testError && <p role="alert" className="text-destructive">{testError}</p>}
          {result && <div role="status" className="space-y-2"><p className="font-medium">{result.text || 'No se detectó texto.'}</p><p className="text-sm text-muted-foreground">Modelo: {result.model_id} · {result.trained ? 'entrenado' : 'base'}</p>{expected.trim() && <p>Comparación esperada: {expected}</p>}</div>}
        </section>
      </TabsContent>
    </Tabs>
  </main>
}

function EvaluationView({ evaluation }: { evaluation: Evaluation }) {
  const metric = (value: Metrics) => value ? `${(value.wer * 100).toFixed(1)}% WER · ${(value.cer * 100).toFixed(1)}% CER` : 'Pendiente'
  return <section className="space-y-3 rounded-lg border border-border p-4" aria-label="Evaluación de voz">
    <h3 className="font-medium">Evaluación · época seleccionada {evaluation.selected_epoch ?? '—'}</h3>
    <p>Fase: {evaluation.phase}</p>
    <p>Entrenamiento {evaluation.dataset.train} · validación {evaluation.dataset.validation} · prueba {evaluation.dataset.test}</p>
    <p className="text-sm text-muted-foreground">WER y CER miden errores de palabras y caracteres: menor es mejor, no son una garantía de precisión. Es una prueba de grabaciones separadas con voces conocidas.</p>
    <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th className="p-2">Conjunto</th><th className="p-2">Whisper base</th><th className="p-2">Modelo nuevo</th></tr></thead><tbody>{(['validation', 'test'] as const).map(split => <tr className="border-t border-border" key={split}><td className="p-2">{split === 'validation' ? 'Validación' : 'Prueba'}</td><td className="p-2">{metric(evaluation.baseline[split])}</td><td className="p-2">{metric(evaluation.candidate[split])}</td></tr>)}</tbody></table></div>
    {!!evaluation.candidate.test?.examples.length && <ul className="space-y-2">{evaluation.candidate.test.examples.map(example => <li key={example.id} className="rounded-md bg-muted/40 p-3 text-sm"><p>Referencia: {example.reference}</p><p>Reconocida: {example.text || '(sin texto)'}</p></li>)}</ul>}
  </section>
}
