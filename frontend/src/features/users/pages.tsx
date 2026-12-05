import { useEffect, useState } from 'react'
import { Download, Plus } from 'lucide-react'
import type { FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { apiRequest } from '@/lib/api-client'
import { downloadPdfReport } from '@/lib/pdf-report'
import { roleLabel, statusLabel } from '@/lib/ui-labels'
import { useAuthStore } from '@/stores/auth-store'

type User = { id: number; email: string; display_name: string; status: string; roles: string[]; permissions: string[] }
type UserList = { items: User[]; total: number }
const inputClass = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50'
const cardClass = 'rounded-xl border border-border bg-card p-6 shadow-sm'
export function UsersPage() {
  const [users, setUsers] = useState<User[]>([])
  const [form, setForm] = useState({ email: '', display_name: '', password: '', role: 'Administrative staff' })
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [createOpen, setCreateOpen] = useState(false)
  const currentUser = useAuthStore((state) => state.user)

  function exportReport() {
    downloadPdfReport({
      filenamePrefix: 'reporte-personal-administrativo',
      title: 'Reporte de Personal Administrativo',
      subtitle: 'Cuentas administrativas y roles asignados en LingaIA',
      generatedBy: currentUser?.display_name || currentUser?.email,
      kpis: [
        { label: 'Total cuentas', value: users.length },
        { label: 'Activas', value: users.filter((item) => item.status === 'active').length },
        { label: 'Inactivas', value: users.filter((item) => item.status !== 'active').length },
      ],
      sections: [
        {
          title: 'Listado de cuentas administrativas',
          columns: [
            { header: 'Nombre', widthWeight: 1.8 },
            { header: 'Correo', widthWeight: 2.2 },
            { header: 'Roles', widthWeight: 1.6 },
            { header: 'Estado', widthWeight: 0.9 },
          ],
          rows: users.map((user) => [
            user.display_name,
            user.email,
            user.roles.map(roleLabel).join(', ') || '—',
            statusLabel(user.status),
          ]),
          emptyMessage: 'No hay cuentas administrativas registradas.',
        },
      ],
    })
  }

  async function loadUsers() {
    setLoading(true)
    try {
      const result = await apiRequest<UserList>('/users')
      setUsers(result.items)
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudieron cargar los usuarios.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void loadUsers() }, [])

  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    try {
      const created = await apiRequest<User>('/users', {
        method: 'POST',
        body: JSON.stringify(form),
      })
      setUsers((current) => [created, ...current])
      setForm({ email: '', display_name: '', password: '', role: 'Administrative staff' })
      setCreateOpen(false)
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudo crear el usuario.')
    }
  }

  async function deactivateUser(user: User) {
    try {
      await apiRequest<void>(`/users/${user.id}/deactivate`, { method: 'POST' })
      setUsers((current) => current.map((item) => item.id === user.id ? { ...item, status: 'inactive' } : item))
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudo desactivar el usuario.')
    }
  }

  return (
    <main className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="mt-1 text-xl font-semibold tracking-tight">Personal administrativo</h1>
          <p className="mt-1 text-muted-foreground">Administrá las cuentas de acceso del personal administrativo.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" className="h-9 gap-2 px-3" type="button" onClick={exportReport}><Download className="size-4" aria-hidden="true" />Descargar reporte</Button>
          <Button className="h-9 gap-2 px-3" onClick={() => setCreateOpen(true)}><Plus className="size-4" aria-hidden="true" />Crear administrativo</Button>
        </div>
      </header>
      {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Crear personal administrativo</DialogTitle>
            <DialogDescription>Completá los datos de la cuenta y elegí el perfil administrativo correspondiente.</DialogDescription>
          </DialogHeader>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={createUser}>
            <label>Correo electrónico<input className={inputClass} type="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })}/></label>
            <label>Nombre visible<input className={inputClass} required value={form.display_name} onChange={(event) => setForm({ ...form, display_name: event.target.value })}/></label>
            <label>Contraseña<input className={inputClass} type="password" minLength={8} required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })}/></label>
            <label>Rol administrativo<Select value={form.role} onValueChange={(value) => setForm({ ...form, role: value ?? 'Administrative staff' })}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná un rol">{form.role === 'Administrator' ? 'Administrador' : 'Personal administrativo'}</SelectValue></SelectTrigger><SelectContent><SelectItem value="Administrator">Administrador</SelectItem><SelectItem value="Administrative staff">Personal administrativo</SelectItem></SelectContent></Select></label>
            <div className="flex justify-end gap-2 sm:col-span-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancelar</Button>
              <Button type="submit">Crear administrativo</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
      <section className={cardClass}>
        <div className="mb-4 border-b border-border pb-3"><h2 className="text-base font-semibold">Cuentas administrativas ({users.length})</h2><p className="mt-1 text-sm text-muted-foreground">Administrá las cuentas registradas.</p></div>
        {loading ? <p className="text-muted-foreground">Cargando usuarios…</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground"><tr className="hover:bg-transparent"><th className="h-10 px-3">Nombre</th><th className="px-3">Correo</th><th className="px-3">Roles</th><th className="px-3">Estado</th><th className="px-3" /></tr></thead><tbody>{users.map((user) => <tr className="border-b border-border transition-colors hover:bg-muted/50" key={user.id}><td className="px-3 py-3 font-medium">{user.display_name}</td><td className="px-3 py-3">{user.email}</td><td className="px-3 py-3">{user.roles.map(roleLabel).join(', ') || '—'}</td><td className="px-3 py-3">{statusLabel(user.status)}</td><td className="px-3 py-3 text-right">{user.status === 'active' && <Button variant="destructive" size="sm" type="button" onClick={() => void deactivateUser(user)}>Desactivar</Button>}</td></tr>)}</tbody></table></div>}
      </section>
    </main>
  )
}
