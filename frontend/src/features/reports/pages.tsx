import { useEffect, useState, type FormEvent } from 'react'
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from 'recharts'
import { ApiError, apiRequest } from '@/lib/api-client'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ChartContainer, ChartTooltip, ChartTooltipContent } from '@/components/ui/chart'
import { getAuditEvents, getReportSummary, type AuditEventList, type ReportSummary, type SummaryFilters } from './api'

const card = 'rounded-xl border border-border bg-card p-6 shadow-sm'
const input = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm text-foreground'
const emptyFilters: SummaryFilters = { fromDate: '', toDate: '', language: '', staffId: '' }
type StaffOption = { id: number; full_name: string; position: string }

function ErrorState({ error }: { error: unknown }) {
  const forbidden = error instanceof ApiError && error.status === 403
  return <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{forbidden ? 'No tenés permiso para consultar esta información.' : error instanceof Error ? error.message : 'No se pudo cargar la información.'}</p>
}

export function ReportsPage() {
  const [filters, setFilters] = useState(emptyFilters)
  const [summary, setSummary] = useState<ReportSummary | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)
  const [staff, setStaff] = useState<StaffOption[]>([])
  async function load(next = filters) {
    setLoading(true); setError(null)
    try { setSummary(await getReportSummary(next)) } catch (err) { setError(err) } finally { setLoading(false) }
  }
  useEffect(() => { void load(emptyFilters); void apiRequest<{ items: StaffOption[] }>('/staff').then((result) => setStaff(result.items ?? [])).catch(() => setStaff([])) }, [])
  function update(key: keyof SummaryFilters, value: string) { setFilters((current) => ({ ...current, [key]: value })) }
  function submit(event: FormEvent) { event.preventDefault(); void load(filters) }
  const languageData = summary?.by_language ?? []
  const staffData = summary?.by_staff ?? []
  return <main className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
    <header><h1 className="mt-1 text-xl font-semibold">Reportes de atenciones</h1><p className="mt-1 text-muted-foreground">Filtrá los resultados y visualizá la actividad clínica.</p></header>
    <section className={`${card} space-y-6`} aria-label="Resultados del reporte">
      <div className="border-b border-border pb-5"><h2 className="font-semibold">Filtros del reporte</h2><form onSubmit={submit} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <label>Desde<input aria-label="Desde" className={input} type="date" value={filters.fromDate} onChange={(e) => update('fromDate', e.target.value)}/></label>
        <label>Hasta<input aria-label="Hasta" className={input} type="date" value={filters.toDate} onChange={(e) => update('toDate', e.target.value)}/></label>
        <label>Lengua<input aria-label="Lengua" className={input} value={filters.language} onChange={(e) => update('language', e.target.value)} placeholder="Todas"/></label>
        <label>Personal<Select value={filters.staffId || 'all'} onValueChange={(value) => update('staffId', value === 'all' ? '' : value ?? '')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Todo el personal">{filters.staffId ? staff.find((member) => String(member.id) === filters.staffId)?.full_name : 'Todo el personal'}</SelectValue></SelectTrigger><SelectContent><SelectItem value="all">Todo el personal</SelectItem>{staff.map((member) => <SelectItem key={member.id} value={String(member.id)}>{member.full_name} · {member.position}</SelectItem>)}</SelectContent></Select></label>
        <div className="flex items-end"><Button type="submit">Aplicar filtros</Button></div>
      </form></div>
      {error != null && <ErrorState error={error} />}
      {loading ? <p role="status" className="text-muted-foreground">Cargando reportes…</p> : summary && <>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[['Citas totales', summary.total_appointments], ['Citas programadas', summary.scheduled_appointments], ['Citas canceladas', summary.cancelled_appointments], ['Atenciones', summary.total_consultations]].map(([label, value]) => <div key={label} className="border-l-2 border-primary pl-4"><p className="text-sm text-muted-foreground">{label}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p></div>)}</div>
        <div className="grid gap-8 border-t border-border pt-6 xl:grid-cols-2">
          <div><div className="mb-3"><h2 className="font-semibold">Atenciones por lengua</h2><p className="text-sm text-muted-foreground">Cantidad de consultas agrupadas por lengua.</p></div>{languageData.length ? <ChartContainer config={{ consultations: { label: 'Atenciones', color: 'var(--chart-1)' } }} className="h-64 w-full aspect-auto"><BarChart accessibilityLayer data={languageData} margin={{ left: 0, right: 8 }}><CartesianGrid vertical={false}/><XAxis dataKey="language" tickLine={false} axisLine={false} tickMargin={8}/><YAxis allowDecimals={false} tickLine={false} axisLine={false}/><ChartTooltip cursor={false} content={<ChartTooltipContent/>}/><Bar dataKey="consultations" fill="var(--color-consultations)" radius={4}/></BarChart></ChartContainer> : <p className="py-10 text-muted-foreground">Sin resultados.</p>}</div>
          <div><div className="mb-3"><h2 className="font-semibold">Atenciones por personal</h2><p className="text-sm text-muted-foreground">Cantidad de consultas registradas por profesional.</p></div>{staffData.length ? <ChartContainer config={{ consultations: { label: 'Atenciones', color: 'var(--chart-2)' } }} className="h-64 w-full aspect-auto"><BarChart accessibilityLayer data={staffData} layout="vertical" margin={{ left: 8, right: 12 }}><CartesianGrid horizontal={false}/><XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false}/><YAxis dataKey="staff_name" type="category" width={90} tickLine={false} axisLine={false} tickMargin={8}/><ChartTooltip cursor={false} content={<ChartTooltipContent/>}/><Bar dataKey="consultations" fill="var(--color-consultations)" radius={4}/></BarChart></ChartContainer> : <p className="py-10 text-muted-foreground">Sin resultados.</p>}</div>
        </div>
      </>}
    </section>
  </main>
}

export function AuditPage() {
  const [data, setData] = useState<AuditEventList | null>(null)
  const [page, setPage] = useState(1)
  const [viewKey, setViewKey] = useState('')
  const [submittedViewKey, setSubmittedViewKey] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)
  useEffect(() => {
    if (!submittedViewKey) {
      setData(null)
      setLoading(false)
      return
    }
    let active = true
    setLoading(true); setError(null)
    void getAuditEvents(page, 25, submittedViewKey).then((result) => { if (active) setData(result) }).catch((err: unknown) => { if (active) setError(err) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [page, submittedViewKey])
  function unlock(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPage(1)
    setData(null)
    setError(null)
    setSubmittedViewKey(viewKey)
  }
  const pageCount = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1
  return <main className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
    <header><h1 className="mt-1 text-xl font-semibold">Bitácora de auditoría</h1><p className="mt-1 text-muted-foreground">Eventos recientes del sistema. Los recursos se muestran enmascarados por el servidor.</p></header>
    <section className={`${card} space-y-6`}><div className="border-b border-border pb-5"><h2 className="font-semibold">Acceso a la bitácora</h2><p className="mt-1 text-sm text-muted-foreground">Ingresá la clave para consultar los eventos registrados.</p><form className="mt-4 flex flex-col gap-3 sm:flex-row" onSubmit={unlock}><input aria-label="Clave de visualización" className={`${input} mt-0 flex-1`} type="password" autoComplete="off" value={viewKey} onChange={(event) => setViewKey(event.target.value)} placeholder="Clave de visualización" required /><Button className="h-10 shrink-0" type="submit">Ver bitácora</Button></form></div><div className="space-y-4"><h2 className="font-semibold">Eventos registrados</h2>{error != null && <ErrorState error={error} />}{loading ? <p role="status" className="text-muted-foreground">Cargando bitácora…</p> : data?.items.length ? <><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b border-border text-muted-foreground"><th className="p-2">Fecha</th><th className="p-2">Acción</th><th className="p-2">Recurso (enmascarado)</th><th className="p-2">Resultado</th><th className="p-2">Actor</th></tr></thead><tbody>{data.items.map((event) => <tr className="border-b border-border" key={event.id}><td className="p-2">{new Date(event.occurred_at).toLocaleString('es')}</td><td className="p-2">{event.action}</td><td className="p-2">{event.resource}</td><td className="p-2">{event.result}</td><td className="p-2">{event.actor_id ?? '—'}</td></tr>)}</tbody></table></div><div className="flex items-center justify-between"><span className="text-sm text-muted-foreground">Página {page} de {pageCount} · {data.total} eventos</span><div className="flex gap-2"><Button variant="outline" disabled={page <= 1} onClick={() => setPage((current) => current - 1)}>Anterior</Button><Button variant="outline" disabled={page >= pageCount} onClick={() => setPage((current) => current + 1)}>Siguiente</Button></div></div></> : <p className="text-muted-foreground">No hay eventos de auditoría.</p>}</div></section>
  </main>
}
