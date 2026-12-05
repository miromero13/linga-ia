import { useEffect, useRef, useState } from 'react'
import { Outlet } from 'react-router-dom'
import type { ChangeEvent, DragEvent, FormEvent } from 'react'
import { Upload } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { AccessDenied } from '@/features/auth/guards'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { parseDatasetCsv, templateCsv, type ParsedDatasetCsv } from './csv'

type Dataset = { id: number; name: string; language: string; phrase_count: number; word_count: number; status: string; created_at: string }
type DatasetList = { items: Dataset[] }
const languages = [
  { code: 'qu', label: 'Quechua', enabled: true },
  { code: 'gn', label: 'Guaraní', enabled: false },
  { code: 'ay', label: 'Aymara', enabled: false },
]
const inputClass = 'mt-1 min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring/50'

export function DatasetAdminRoute() {
  const isAdministrator = useAuthStore((state) => state.user?.roles.includes('Administrator') ?? false)
  return isAdministrator ? <Outlet /> : <AccessDenied />
}

export function DatasetsPage() {
  const user = useAuthStore((state) => state.user)
  const [items, setItems] = useState<Dataset[]>([])
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const [language, setLanguage] = useState('qu')
  const [filename, setFilename] = useState('')
  const [csvText, setCsvText] = useState('')
  const [preview, setPreview] = useState<ParsedDatasetCsv | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [working, setWorking] = useState(false)
  const [fileLoading, setFileLoading] = useState(false)
  const [dragging, setDragging] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const generation = useRef(0)
  const listGeneration = useRef(0)
  const mounted = useRef(false)
  const authorized = user?.roles.includes('Administrator') ?? false

  async function load() {
    if (!authorized) return
    const current = ++listGeneration.current
    setLoading(true); setListError(null)
    try {
      const result = await apiRequest<DatasetList>('/datasets')
      if (mounted.current && current === listGeneration.current && useAuthStore.getState().user?.roles.includes('Administrator')) setItems(result.items)
    } catch (error) {
      if (mounted.current && current === listGeneration.current) setListError(error instanceof Error ? error.message : 'No se pudieron cargar los datasets.')
    } finally {
      if (mounted.current && current === listGeneration.current) setLoading(false)
    }
  }
  useEffect(() => {
    mounted.current = true
    void load()
    return () => { mounted.current = false; listGeneration.current += 1; generation.current += 1 }
  }, [authorized])
  useEffect(() => {
    if (!authorized) { generation.current += 1; setWorking(false); setFileLoading(false); setOpen(false) }
  }, [authorized])
  if (!authorized) return <AccessDenied />

  function resetDialog(nextOpen: boolean, force = false) {
    if (!nextOpen && working && !force) return
    if (!nextOpen) { generation.current += 1; setFilename(''); setCsvText(''); setPreview(null); setFormError(null); setLanguage('qu'); setWorking(false); setFileLoading(false); setDragging(false) }
    setOpen(nextOpen)
  }
  async function acceptFile(file: File) {
    if (working || fileLoading) return
    const current = ++generation.current
    setFilename(file.name); setCsvText(''); setPreview(null); setFormError(null); setFileLoading(false)
    if (file.name.length > 160) { setFormError('El nombre del archivo CSV no puede superar 160 caracteres.'); return }
    if (!file.name.toLowerCase().endsWith('.csv')) { setFormError('Solo se aceptan archivos CSV. Si usás Excel, guardalo como CSV UTF-8.'); return }
    if (file.size > 2 * 1024 * 1024) { setFormError('El archivo CSV supera el límite de 2 MiB.'); return }
    setFileLoading(true)
    try {
      const text = await file.text()
      if (current !== generation.current || !open) return
      const parsed = parseDatasetCsv(text)
      setCsvText(text); setPreview(parsed)
    } catch (error) {
      if (current === generation.current) setFormError(error instanceof Error ? error.message : 'No se pudo leer el archivo CSV.')
    } finally {
      if (current === generation.current) setFileLoading(false)
    }
  }
  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (file) void acceptFile(file)
  }
  function openFilePicker() {
    if (working || fileLoading || !fileInput.current) return
    fileInput.current.value = ''
    fileInput.current.click()
  }
  function dropFiles(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault()
    setDragging(false)
    if (working || fileLoading) return
    const files = Array.from(event.dataTransfer.files)
    if (files.length !== 1) {
      setFilename(''); setCsvText(''); setPreview(null)
      setFormError(files.length ? 'Seleccioná un solo archivo CSV.' : 'No se recibió ningún archivo CSV.')
      return
    }
    void acceptFile(files[0])
  }
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (working || !preview || !csvText || !authorized) return
    const current = generation.current
    setWorking(true); setFormError(null)
    try {
      const created = await apiRequest<Dataset>('/datasets', { method: 'POST', body: JSON.stringify({ language, filename, csv_text: csvText }) })
      if (current !== generation.current || !open || !useAuthStore.getState().user?.roles.includes('Administrator')) return
      setItems((existing) => [created, ...existing]); resetDialog(false, true)
    } catch (error) {
      if (current === generation.current) setFormError(error instanceof Error ? error.message : 'No se pudo importar el dataset.')
    } finally { if (current === generation.current) setWorking(false) }
  }
  function downloadTemplate() {
    const url = URL.createObjectURL(new Blob([templateCsv()], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url; link.download = 'plantilla-dataset.csv'; link.hidden = true
    document.body.append(link); link.click(); link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 0)
  }
  const languageName = (value: string) => languages.find((option) => option.code === value)?.label ?? value
  return <section className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
    <header className="flex flex-wrap items-end justify-between gap-4"><div><h1 className="mt-1 text-xl font-semibold tracking-tight">Datasets</h1><p className="mt-1 text-muted-foreground">Los pares Quechua orientan la traducción en ambas direcciones sin entrenar pesos; cargá un dataset con ejemplos válidos antes de traducir. Sin referencias, el traductor no usa el modelo general como alternativa. Aymara y Guaraní se almacenan, pero no influyen en el traductor.</p></div><div className="flex flex-wrap gap-2"><Button variant="outline" onClick={downloadTemplate}>Plantilla CSV</Button><Button onClick={() => resetDialog(true)}>Crear dataset</Button></div></header>
    {listError && <div role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{listError}<Button variant="outline" className="ml-3" onClick={() => void load()}>Reintentar</Button></div>}
    {loading ? <p role="status" className="text-muted-foreground">Cargando datasets…</p> : !listError && items.length === 0 ? <section className="rounded-xl border border-border bg-card p-6"><h2 className="font-semibold">Todavía no hay datasets.</h2><p className="mt-1 text-sm text-muted-foreground">Creá un dataset para importar pares de texto.</p></section> : !listError && <div className="rounded-xl border border-border bg-card"><Table><TableHeader><TableRow>{['Nombre', 'Idioma', 'Frases', 'Palabras', 'Estado', 'Fecha'].map((heading) => <TableHead key={heading}>{heading}</TableHead>)}</TableRow></TableHeader><TableBody>{items.map((item) => <TableRow key={item.id}><TableCell className="max-w-64 whitespace-normal font-medium">{item.name}</TableCell><TableCell>{languageName(item.language)}</TableCell><TableCell>{item.phrase_count}</TableCell><TableCell>{item.word_count}</TableCell><TableCell>{item.status === 'simulated' ? 'Simulación completada' : item.status}</TableCell><TableCell>{new Intl.DateTimeFormat('es', { dateStyle: 'medium' }).format(new Date(item.created_at))}</TableCell></TableRow>)}</TableBody></Table></div>}
    <Dialog open={open} onOpenChange={(nextOpen) => resetDialog(nextOpen)}><DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl"><DialogHeader><DialogTitle>Crear dataset</DialogTitle><DialogDescription>Importación CSV y simulación; no se ejecuta entrenamiento de un modelo.</DialogDescription></DialogHeader>
      <form className="space-y-4" onSubmit={submit}>
        <div className="space-y-1"><label htmlFor="dataset-language" className="block text-sm font-medium">Idioma</label><Select value={language} onValueChange={(value) => { if (value && languages.some((option) => option.code === value && option.enabled)) setLanguage(value) }}><SelectTrigger id="dataset-language" aria-label="Idioma" disabled={working || fileLoading} className={`${inputClass} mt-0 flex items-center justify-between h-10`}><SelectValue>{languageName(language)}</SelectValue></SelectTrigger><SelectContent>{languages.map((option) => <SelectItem key={option.code} value={option.code} disabled={!option.enabled}>{option.enabled ? option.label : `${option.label} (Próximamente)`}</SelectItem>)}</SelectContent></Select></div>
        <div className="space-y-2">
          <span className="block text-sm font-medium">Archivo CSV</span>
          <input ref={fileInput} aria-label="Archivo CSV" className="sr-only" type="file" accept=".csv,text/csv" onChange={chooseFile} disabled={working || fileLoading} />
          <Button type="button" variant="outline" className={`flex h-auto min-h-36 w-full flex-col gap-3 border-2 border-dashed px-4 py-6 text-center whitespace-normal motion-reduce:transition-none ${dragging ? 'border-primary bg-primary/5' : 'border-border'}`} data-dragging={dragging ? 'true' : 'false'} disabled={working || fileLoading} onClick={openFilePicker} onDragEnter={(event) => { event.preventDefault(); if (!working && !fileLoading) setDragging(true) }} onDragOver={(event) => event.preventDefault()} onDragLeave={(event) => { event.preventDefault(); setDragging(false) }} onDrop={dropFiles}>
            <Upload aria-hidden="true" className="size-6 text-muted-foreground" />
            <span>{filename && preview ? filename : 'Arrastrá un archivo CSV aquí'}</span>
            <span className="text-sm text-muted-foreground"><span className="sr-only">{filename && preview ? 'Reemplazar archivo' : ''}</span><span className="font-medium text-foreground">{filename && preview ? 'Reemplazar archivo' : 'Seleccionar archivo'}</span>{fileLoading ? ' · Leyendo CSV…' : !preview ? ' o hacé clic para buscar' : ''}</span>
          </Button>
          <p className="text-xs text-muted-foreground">Si partís de Excel, guardá el archivo como CSV UTF-8. Columnas requeridas: texto_origen y texto_espanol; audio_path es opcional.</p>
          {!preview && <p className="text-xs text-muted-foreground">Audio opcional: se tomarán las referencias de audio_path del CSV</p>}
        </div>
        {preview && <section aria-label="Vista previa" className="rounded-md border border-border p-3"><h3 className="font-medium">Vista previa</h3><p className="mt-1 text-sm text-muted-foreground">{preview.rows.length} frases · {preview.wordCount} palabras de origen · {preview.rows.filter((row) => row.audio_path.trim()).length} filas con referencia de audio</p><div className="mt-2 max-h-40 overflow-auto text-sm">{preview.rows.slice(0, 5).map((row, index) => <p className="border-t border-border py-2" key={index}><strong>{row.texto_origen}</strong> — {row.texto_espanol}{row.audio_path && <span className="block text-xs text-muted-foreground">Audio (metadato): {row.audio_path}</span>}</p>)}</div></section>}
        {formError && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{formError}</p>}
        <p className="text-xs text-muted-foreground">Entrenar ejecuta únicamente una simulación de importación; no cambia ni conecta modelos.</p>
        <div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => resetDialog(false)} disabled={working}>Cancelar</Button><Button type="submit" disabled={working || !preview}>{working ? 'Entrenando…' : 'Entrenar'}</Button></div>
      </form>
    </DialogContent></Dialog>
  </section>
}
