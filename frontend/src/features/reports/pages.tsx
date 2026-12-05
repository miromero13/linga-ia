import { useEffect, useState, type FormEvent } from 'react'
import { ApiError } from '@/lib/api-client'
import { Button } from '@/components/ui/button'
import { getAuditEvents, type AuditEventList } from './api'

const card = 'rounded-xl border border-border bg-card p-6 shadow-sm'
const input = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm text-foreground'

function ErrorState({ error }: { error: unknown }) {
  const forbidden = error instanceof ApiError && error.status === 403
  return (
    <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
      {forbidden
        ? 'No tenés permiso para consultar esta información.'
        : error instanceof Error
          ? error.message
          : 'No se pudo cargar la información.'}
    </p>
  )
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
