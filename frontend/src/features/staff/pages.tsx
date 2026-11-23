import { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import type { FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { apiRequest } from '@/lib/api-client'
import { statusLabel } from '@/lib/ui-labels'

type Staff = { id: number; user_id: number | null; full_name: string; position: string; specialty: string | null; status: string }
type StaffList = { items: Staff[]; total: number }
const inputClass = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50'
const searchInputClass = 'h-9 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50 sm:w-64'
const cardClass = 'rounded-xl border border-border bg-card p-6 shadow-sm'

export function StaffPage() {
  const [staff, setStaff] = useState<Staff[]>([])
  const [search, setSearch] = useState('')
  const [form, setForm] = useState({ full_name: '', position: '', specialty: '', user_id: '' })
  const [error, setError] = useState<string | null>(null)
  const [createOpen, setCreateOpen] = useState(false)

  async function loadStaff(term = search) {
    try {
      const query = term.trim() ? `?search=${encodeURIComponent(term.trim())}` : ''
      const result = await apiRequest<StaffList>(`/staff${query}`)
      setStaff(result.items)
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudo cargar el personal.')
    }
  }

  useEffect(() => { void loadStaff('') }, [])

  async function createStaff(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    try {
      const created = await apiRequest<Staff>('/staff', {
        method: 'POST',
        body: JSON.stringify({ ...form, specialty: form.specialty || null, user_id: form.user_id ? Number(form.user_id) : null }),
      })
      setStaff((current) => [created, ...current])
      setForm({ full_name: '', position: '', specialty: '', user_id: '' })
      setCreateOpen(false)
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudo crear el perfil del personal.')
    }
  }

  async function deactivateStaff(profile: Staff) {
    try {
      await apiRequest<void>(`/staff/${profile.id}/deactivate`, { method: 'POST' })
      setStaff((current) => current.map((item) => item.id === profile.id ? { ...item, status: 'inactive' } : item))
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudo desactivar el perfil del personal.')
    }
  }

  return (
    <main className="mx-auto max-w-6xl space-y-8 px-6 py-10 text-foreground">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-muted-foreground">Administración</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight">Personal médico</h1>
          <p className="mt-1 text-muted-foreground">Mantené los perfiles profesionales y sus cuentas asociadas.</p>
        </div>
        <Button className="h-9 gap-2 px-3" onClick={() => setCreateOpen(true)}><Plus className="size-4" aria-hidden="true" />Crear personal</Button>
      </header>
      {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Crear perfil del personal</DialogTitle>
            <DialogDescription>Completá los datos profesionales del personal médico.</DialogDescription>
          </DialogHeader>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={createStaff}>
            <label>Nombre completo<input className={inputClass} required value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })}/></label>
            <label>Cargo<input className={inputClass} required value={form.position} onChange={(event) => setForm({ ...form, position: event.target.value })}/></label>
            <label>Especialidad<input className={inputClass} value={form.specialty} onChange={(event) => setForm({ ...form, specialty: event.target.value })}/></label>
            <label>ID de cuenta de usuario<input className={inputClass} inputMode="numeric" value={form.user_id} onChange={(event) => setForm({ ...form, user_id: event.target.value })}/></label>
            <div className="flex justify-end gap-2 sm:col-span-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancelar</Button>
              <Button type="submit">Crear personal</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
      <section className={cardClass}>
        <div className="mb-4 flex flex-col gap-3 border-b border-border pb-3 sm:flex-row sm:items-center sm:justify-between">
          <div><h2 className="text-base font-semibold">Directorio del personal ({staff.length})</h2><p className="mt-1 text-sm text-muted-foreground">Consultá y administrá los perfiles registrados.</p></div>
          <form className="flex w-full gap-2 sm:w-auto" onSubmit={(event) => { event.preventDefault(); void loadStaff() }}><input aria-label="Buscar personal" className={searchInputClass} value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Buscar por nombre"/><Button className="h-9 px-3" variant="outline" type="submit">Buscar</Button></form>
        </div>
        <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground"><tr className="hover:bg-transparent"><th className="h-10 px-3">Nombre</th><th className="px-3">Cargo</th><th className="px-3">Especialidad</th><th className="px-3">Estado</th><th className="px-3" /></tr></thead><tbody>{staff.map((profile) => <tr className="border-b border-border transition-colors hover:bg-muted/50" key={profile.id}><td className="px-3 py-3 font-medium">{profile.full_name}</td><td className="px-3 py-3">{profile.position}</td><td className="px-3 py-3">{profile.specialty || '—'}</td><td className="px-3 py-3">{statusLabel(profile.status)}</td><td className="px-3 py-3 text-right">{profile.status === 'active' && <Button variant="destructive" size="sm" type="button" onClick={() => void deactivateStaff(profile)}>Desactivar</Button>}</td></tr>)}</tbody></table></div>
      </section>
    </main>
  )
}
