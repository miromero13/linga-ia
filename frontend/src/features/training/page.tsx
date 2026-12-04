import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { Download, FileSpreadsheet, FlaskConical, Upload } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { AccessDenied } from '@/features/auth/guards'
import { translateText } from '@/features/transcription/api'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { columns, downloadTemplate, parseWorkbook } from './workbook'
import type { TrainingRow } from './workbook'
import { TrainingEvaluationPanel } from './evaluation'
import type { TrainingEvaluation } from './evaluation'

const cardClass = 'rounded-xl border border-border bg-card p-5 shadow-sm sm:p-6'
const inputClass = 'w-full rounded-md border border-input bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring'
type TrainingQuality = { matched: number; total: number; accuracy: number; mismatches: { id: string; expected: string; generated: string }[] }
type TrainingJob = { id: string; status: 'queued' | 'training' | 'completed' | 'failed'; progress: number; rows: number; base_model: string; error: string | null; loss: number | null; epoch: number | null; quality?: TrainingQuality | null; evaluation?: TrainingEvaluation | null; activated?: boolean | null; activation_reason?: string | null }
type TrainingStatus = { job: TrainingJob | null; active_model: { id: string; base_model: string } | null }
const activeJob = (job: TrainingJob | null) => job?.status === 'queued' || job?.status === 'training'

export function TrainingPage() {
  const user = useAuthStore((state) => state.user)
  if (!user?.roles.includes('Administrator')) return <AccessDenied />
  return <TrainingWorkspace canTranslate={user.permissions.includes('translations:use')} />
}

function TrainingWorkspace({ canTranslate }: { canTranslate: boolean }) {
  const [rows, setRows] = useState<TrainingRow[]>([])
  const [filename, setFilename] = useState('')
  const [fileError, setFileError] = useState('')
  const [reading, setReading] = useState(false)
  const selection = useRef(0)
  const [text, setText] = useState('')
  const [result, setResult] = useState('')
  const [testError, setTestError] = useState('')
  const [testing, setTesting] = useState(false)
  const [job, setJob] = useState<TrainingJob | null>(null)
  const [activeModel, setActiveModel] = useState<TrainingStatus['active_model']>(null)
  const [trainingError, setTrainingError] = useState('')
  const [statusError, setStatusError] = useState('')
  const [starting, setStarting] = useState(false)
  const [statusLoading, setStatusLoading] = useState(true)
  const [refreshNonce, setRefreshNonce] = useState(0)
  const statusGeneration = useRef(0)

  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout> | undefined
    let controller: AbortController | undefined
    const refresh = async () => {
      controller = new AbortController()
      const generation = statusGeneration.current
      try {
        const status = await apiRequest<TrainingStatus>('/translations/training', { signal: controller.signal })
        if (disposed || generation !== statusGeneration.current) return
        setStatusLoading(false)
        setStatusError('')
        setJob(status.job)
        setActiveModel(status.active_model)
        if (activeJob(status.job)) timer = setTimeout(refresh, 1500)
      } catch (error) {
        if (!disposed && generation === statusGeneration.current && !(error instanceof DOMException && error.name === 'AbortError')) {
          setStatusLoading(false)
          setStatusError(error instanceof Error ? error.message : 'No se pudo consultar el entrenamiento.')
        }
      }
    }
    void refresh()
    return () => { disposed = true; if (timer) clearTimeout(timer); controller?.abort() }
  }, [job?.id, refreshNonce])

  async function startTraining() {
    if (!rows.length || starting || statusLoading || activeJob(job)) return
    statusGeneration.current += 1
    setStarting(true)
    setTrainingError('')
    try {
      const started = await apiRequest<TrainingJob>('/translations/training', { method: 'POST', body: JSON.stringify({ rows: rows.map(({ id, source_language, source_text, target_language, target_text }) => ({ id, source_language, source_text, target_language, target_text })) }) })
      setJob(started)
      if (started.status === 'completed') {
        const status = await apiRequest<TrainingStatus>('/translations/training')
        setJob(status.job)
        setActiveModel(status.active_model)
      }
    } catch (error) { setTrainingError(error instanceof Error ? error.message : 'No se pudo iniciar el entrenamiento.') }
    finally { setStarting(false); setRefreshNonce((value) => value + 1) }
  }

  async function loadFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    const request = ++selection.current
    setRows([])
    setFilename('')
    setFileError('')
    setReading(false)
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.xls') || file.size > 2 * 1024 * 1024) {
      setFileError('Seleccioná la plantilla .xls XML completada (máximo 2 MB). Los archivos .xlsx todavía no están admitidos.')
      return
    }
    setReading(true)
    try {
      const content = await file.text()
      if (request !== selection.current) return
      const parsed = parseWorkbook(content)
      setRows(parsed)
      setFilename(file.name)
    } catch (error) {
      if (request === selection.current) setFileError(error instanceof Error ? error.message : 'No se pudo leer el archivo.')
    } finally {
      if (request === selection.current) setReading(false)
    }
  }

  async function testTranslation(event: FormEvent) {
    event.preventDefault()
    if (!text.trim() || testing || !canTranslate) return
    setTesting(true)
    setTestError('')
    setResult('')
    try {
      const response = await translateText(text.trim(), 'quy')
      setResult(response.translatedText)
    } catch (error) {
      setTestError(error instanceof Error ? error.message : 'No se pudo traducir. El texto no se perdió.')
    } finally { setTesting(false) }
  }

  return (
    <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-8 text-foreground sm:px-8">
      <header className="space-y-2">
        <p className="text-sm text-muted-foreground">Administración / Modelos de traducción</p>
        <h1 className="text-2xl font-semibold tracking-tight">Traducción IA</h1>
        <p className="max-w-2xl text-sm text-muted-foreground">Prepará tus frases quechua–español y probá las traducciones sin salir de LingaIA.</p>
      </header>
      <Tabs defaultValue="training" className="gap-6">
        <TabsList className="h-11 w-full sm:w-fit" aria-label="Herramientas de traducción">
          <TabsTrigger className="px-4" value="training"><FileSpreadsheet aria-hidden="true" />Entrenamiento</TabsTrigger>
          <TabsTrigger className="px-4" value="tester"><FlaskConical aria-hidden="true" />Probador</TabsTrigger>
        </TabsList>
        <TabsContent value="training" className="space-y-5">
          <section className={cardClass}>
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="max-w-xl space-y-2">
                <h2 className="text-lg font-semibold">1. Prepará el Excel</h2>
                <p className="text-sm text-muted-foreground">Una fila por frase: texto en quechua y su traducción escrita al español. No necesitás audio; la columna opcional audio_path se ignora en este entrenamiento de texto.</p>
              </div>
              <Button variant="outline" onClick={downloadTemplate}><Download aria-hidden="true" />Descargar plantilla Excel</Button>
            </div>
            <p className="mt-4 text-sm text-muted-foreground">Formato Excel 2003 XML (.xls). Conservá ese formato al guardar; no lo conviertas a .xlsx.</p>
            <div className="mt-4 overflow-x-auto rounded-md border border-border">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Columnas de la plantilla Excel</caption>
                <thead className="bg-muted"><tr>{columns.map((column) => <th className="whitespace-nowrap px-3 py-3 font-medium" key={column}>{column}</th>)}</tr></thead>
                <tbody><tr><td className="px-3 py-3">Q001</td><td className="px-3 py-3">quy</td><td className="px-3 py-3">Texto quechua</td><td className="px-3 py-3">es</td><td className="px-3 py-3">Traducción española</td></tr></tbody>
              </table>
            </div>
          </section>
          <section className={`${cardClass} space-y-4`}>
            <h2 className="text-lg font-semibold">2. Cargá y revisá las frases</h2>
            <div className="rounded-lg border border-dashed border-input p-5">
              <label htmlFor="training-file" className="mb-3 flex items-center gap-2 font-medium"><Upload className="size-4" aria-hidden="true" />Archivo Excel</label>
              <input id="training-file" type="file" accept=".xls" onChange={(event) => void loadFile(event)} className={`${inputClass} file:mr-3 file:rounded file:border-0 file:bg-muted file:px-3 file:py-1 file:text-foreground`} aria-describedby="file-help" />
              <p id="file-help" className="mt-3 text-sm text-muted-foreground">Máximo 2 MB y 5.000 filas. La vista previa es local. Al iniciar el entrenamiento se envían y guardan únicamente los pares de texto en el servidor.</p>
            </div>
            {reading && <p role="status">Leyendo archivo…</p>}
            {fileError && <p role="alert" className="text-sm text-destructive">{fileError}</p>}
            {rows.length > 0 ? <>
              <div role="status"><p className="font-medium">{rows.length} frases listas para revisar.</p><p className="break-all text-sm text-muted-foreground">{filename} · Quechua → Español · Vista previa de las primeras 10 filas</p></div>
              <div className="overflow-x-auto rounded-md border border-border"><table className="w-full text-left text-sm"><caption className="sr-only">Vista previa del dataset</caption><thead className="bg-muted"><tr><th className="px-3 py-3">ID</th><th className="px-3 py-3">Quechua</th><th className="px-3 py-3">Español</th></tr></thead><tbody>{rows.slice(0, 10).map((row, index) => <tr key={`${row.id}-${index}`} className="border-t border-border"><td className="px-3 py-3">{row.id}</td><td className="min-w-48 px-3 py-3 break-words">{row.source_text}</td><td className="min-w-48 px-3 py-3 break-words">{row.target_text}</td></tr>)}</tbody></table></div>
            </> : !reading && <p className="text-sm text-muted-foreground">Todavía no hay un dataset cargado.</p>}
          </section>
          <section className={`${cardClass} space-y-3`}>
            <h2 className="text-lg font-semibold">3. Entrenamiento del modelo</h2>
            <p className="text-sm text-muted-foreground">Cada inicio vuelve al modelo base. Limpia duplicados, rechaza contradicciones y separa familias entre entrenamiento, validación y prueba. La validación elige el checkpoint; solo se activa si mejora la prueba frente a NLLB base sin retroceder en validación. No se buscan respuestas en el Excel.</p>
            <Button disabled={!rows.length || starting || statusLoading || activeJob(job)} onClick={() => void startTraining()}>{starting ? 'Iniciando…' : activeJob(job) ? 'Entrenamiento en curso…' : 'Iniciar entrenamiento'}</Button>
            {job && <p role="status">Trabajo {job.id}: {job.status}{activeJob(job) ? ` · ${job.progress}%` : ''}{job.status === 'completed' ? ' · Entrenamiento completado.' : ''}{job.status === 'failed' ? ` · ${job.error ?? 'Error de entrenamiento.'}` : ''}</p>}
            <p className="text-sm text-muted-foreground">Necesitás al menos tres familias distintas de frases. El ajuste usa solo la parte de entrenamiento y puede detenerse si la validación deja de mejorar. Hasta 30 épocas por defecto; puede tardar varios minutos. No se agregan traducciones inventadas.</p>
            {job?.epoch != null && job.epoch > 0 && <p className="text-sm text-muted-foreground">Época: {job.epoch}{job.loss != null ? ` · Pérdida: ${job.loss.toFixed(4)}` : ''}</p>}
            {job?.evaluation && <TrainingEvaluationPanel evaluation={job.evaluation} activated={job.activated} />}
            {job?.quality && !job.evaluation && <div className="space-y-3">
              <p className="font-medium">Pares reproducidos por el modelo: {job.quality.matched}/{job.quality.total}</p>
              <p className="text-sm text-muted-foreground">Ajuste sobre el dataset de entrenamiento, no evaluación independiente. Solo se ignoran mayúsculas, espacios y puntuación al comparar.</p>
              {job.quality.mismatches.length > 0 && <div className="overflow-x-auto"><table className="w-full text-left text-sm"><caption className="sr-only">Ejemplos que el modelo todavía no aprendió</caption><thead><tr><th className="p-2">ID</th><th className="p-2">Traducción esperada</th><th className="p-2">Generada por el modelo</th></tr></thead><tbody>{job.quality.mismatches.map((row) => <tr key={row.id} className="border-t border-border"><td className="p-2">{row.id}</td><td className="p-2">{row.expected}</td><td className="p-2">{row.generated}</td></tr>)}</tbody></table></div>}
            </div>}
            {job?.status === 'completed' && job.quality && !job.evaluation && <p className="text-sm text-muted-foreground">Este trabajo anterior midió memorización, no una prueba independiente. Volvé a entrenar para usar la separación automática.</p>}
            {job?.status === 'completed' && !job.quality && !job.evaluation && <p className="text-sm text-muted-foreground">Este entrenamiento anterior no verificó las traducciones generadas. Volvé a entrenar para aplicar el criterio nuevo.</p>}
            {statusLoading && <p role="status">Consultando el estado del entrenamiento…</p>}
            <Button variant="outline" disabled={starting || statusLoading} onClick={() => { setStatusLoading(true); setRefreshNonce((value) => value + 1) }}>Actualizar estado</Button>
            {trainingError && <p role="alert" className="text-destructive">{trainingError}</p>}
            {statusError && <p role="alert" className="text-destructive">{statusError}</p>}
          </section>
        </TabsContent>
        <TabsContent value="tester" className="space-y-5">
          <section className={`${cardClass} space-y-4`}>
            <div><h2 className="text-lg font-semibold">Probá una traducción</h2><p className="mt-2 text-sm text-muted-foreground">{activeModel ? `Modelo activo: ${activeModel.id} (base ${activeModel.base_model}).` : 'Modelo base del servidor; todavía no hay un modelo entrenado activo.'} El probador envía texto al servicio actual; resultados pueden ser incorrectos.</p></div>
            <form onSubmit={(event) => void testTranslation(event)} className="space-y-4">
              <label className="block space-y-2"><span className="font-medium">Texto en quechua</span><textarea className={`${inputClass} min-h-32 resize-y`} value={text} maxLength={2000} onChange={(event) => { setText(event.target.value); setResult(''); setTestError('') }} placeholder="Escribí la frase que querés traducir" disabled={testing} /></label>
              <Button type="submit" disabled={!text.trim() || testing || !canTranslate}>{testing ? 'Traduciendo…' : 'Traducir'}</Button>
              {!canTranslate && <p className="text-sm text-muted-foreground">Tu cuenta necesita el permiso translations:use para usar el probador.</p>}
            </form>
            {testing && <p role="status">Consultando el modelo del servidor…</p>}
            {testError && <p role="alert" className="text-sm text-destructive">{testError}</p>}
            <div className="rounded-lg border border-border bg-muted/30 p-4"><h3 className="font-medium">Traducción al español</h3><p aria-live="polite" className="mt-2 whitespace-pre-wrap break-words text-sm">{result || 'La traducción aparecerá acá.'}</p></div>
          </section>
        </TabsContent>
      </Tabs>
    </main>
  )
}
