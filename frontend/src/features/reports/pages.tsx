import { useEffect, useState, type FormEvent } from 'react'
import { ApiError } from '@/lib/api-client'
import { Button } from '@/components/ui/button'
import { getAuditEvents, getReportSummary, type AuditEventList, type ReportSummary, type SummaryFilters } from './api'

const card = 'rounded-xl border border-border bg-card p-6 shadow-sm'
const input = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm text-foreground'
const emptyFilters: SummaryFilters = { fromDate: '', toDate: '', language: '', staffId: '' }

function ErrorState({ error }: { error: unknown }) {
  const forbidden = error instanceof ApiError && error.status === 403
  return <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{forbidden ? 'No tenés permiso para consultar esta información.' : error instanceof Error ? error.message : 'No se pudo cargar la información.'}</p>
}

export function ReportsPage() {
  const [filters, setFilters] = useState(emptyFilters)
  const [summary, setSummary] = useState<ReportSummary | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)
  async function load(next = filters) {
    setLoading(true); setError(null)
    try { setSummary(await getReportSummary(next)) } catch (err) { setError(err) } finally { setLoading(false) }
  }
  useEffect(() => { void load(emptyFilters) }, [])
  function update(key: keyof SummaryFilters, value: string) { setFilters((current) => ({ ...current, [key]: value })) }
  function submit(event: FormEvent) { event.preventDefault(); void load(filters) }
  return <main className="mx-auto max-w-6xl space-y-6 px-6 py-10 text-foreground">
    <header><p className="text-sm font-semibold uppercase tracking-[0.2em] text-muted-foreground">Análisis</p><h1 className="mt-1 text-xl font-semibold">Reportes de atenciones</h1><p className="mt-1 text-muted-foreground">Consultá los totales por período, lengua y personal.</p></header>
    <section className={`${card} space-y-4`}><h2 className="font-semibold">Filtros</h2><form onSubmit={submit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
      <label>Desde<input aria-label="Desde" className={input} type="date" value={filters.fromDate} onChange={(e) => update('fromDate', e.target.value)}/></label>
      <label>Hasta<input aria-label="Hasta" className={input} type="date" value={filters.toDate} onChange={(e) => update('toDate', e.target.value)}/></label>
      <label>Lengua<input aria-label="Lengua" className={input} value={filters.language} onChange={(e) => update('language', e.target.value)} placeholder="Todas"/></label>
      <label>Personal (ID)<input aria-label="Personal (ID)" className={input} type="number" min="1" value={filters.staffId} onChange={(e) => update('staffId', e.target.value)}/></label>
      <div className="flex items-end"><Button type="submit">Aplicar filtros</Button></div>
    </form></section>
    {error != null && <ErrorState error={error} />}
    {loading ? <p role="status" className="text-muted-foreground">Cargando reportes…</p> : summary && <section className={`${card} space-y-6`} aria-label="Resultados del reporte">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[['Citas totales', summary.total_appointments], ['Citas programadas', summary.scheduled_appointments], ['Citas canceladas', summary.cancelled_appointments], ['Atenciones', summary.total_consultations]].map(([label, value]) => <article key={label} className="rounded-lg bg-muted/50 p-4"><p className="text-sm text-muted-foreground">{label}</p><p className="mt-1 text-2xl font-semibold">{value}</p></article>)}</div>
      <div className="grid gap-6 md:grid-cols-2"><div><h2 className="mb-2 font-semibold">Atenciones por lengua</h2>{summary.by_language.length ? <ul className="divide-y divide-border">{summary.by_language.map((row) => <li className="flex justify-between py-2" key={row.language}><span>{row.language}</span><strong>{row.consultations}</strong></li>)}</ul> : <p className="text-muted-foreground">Sin resultados.</p>}</div>
      <div><h2 className="mb-2 font-semibold">Atenciones por personal</h2>{summary.by_staff.length ? <ul className="divide-y divide-border">{summary.by_staff.map((row) => <li className="flex justify-between py-2" key={row.staff_id}><span>{row.staff_name}</span><strong>{row.consultations}</strong></li>)}</ul> : <p className="text-muted-foreground">Sin resultados.</p>}</div></div>
    </section>}
  </main>
}

export function AuditPage() {
  const [data, setData] = useState<AuditEventList | null>(null)
  const [page, setPage] = useState(1)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let active = true
    setLoading(true); setError(null)
    void getAuditEvents(page).then((result) => { if (active) setData(result) }).catch((err: unknown) => { if (active) setError(err) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [page])
  const pageCount = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1
  return <main className="mx-auto max-w-6xl space-y-6 px-6 py-10 text-foreground">
    <header><p className="text-sm font-semibold uppercase tracking-[0.2em] text-muted-foreground">Seguridad</p><h1 className="mt-1 text-xl font-semibold">Bitácora de auditoría</h1><p className="mt-1 text-muted-foreground">Eventos recientes del sistema. Los recursos se muestran enmascarados por el servidor.</p></header>
    <section className={`${card} space-y-4`}><h2 className="font-semibold">Eventos registrados</h2>{error != null && <ErrorState error={error} />}{loading ? <p role="status" className="text-muted-foreground">Cargando bitácora…</p> : data?.items.length ? <><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b border-border text-muted-foreground"><th className="p-2">Fecha</th><th className="p-2">Acción</th><th className="p-2">Recurso (enmascarado)</th><th className="p-2">Resultado</th><th className="p-2">Actor</th></tr></thead><tbody>{data.items.map((event) => <tr className="border-b border-border" key={event.id}><td className="p-2">{new Date(event.occurred_at).toLocaleString('es')}</td><td className="p-2">{event.action}</td><td className="p-2">{event.resource}</td><td className="p-2">{event.result}</td><td className="p-2">{event.actor_id ?? '—'}</td></tr>)}</tbody></table></div><div className="flex items-center justify-between"><span className="text-sm text-muted-foreground">Página {page} de {pageCount} · {data.total} eventos</span><div className="flex gap-2"><Button variant="outline" disabled={page <= 1} onClick={() => setPage((current) => current - 1)}>Anterior</Button><Button variant="outline" disabled={page >= pageCount} onClick={() => setPage((current) => current + 1)}>Siguiente</Button></div></div></> : <p className="text-muted-foreground">No hay eventos de auditoría.</p>}</section>
  </main>
}
