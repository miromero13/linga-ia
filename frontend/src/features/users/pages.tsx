import { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import type { FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { apiRequest } from '@/lib/api-client'
import { roleKey, roleLabel, statusLabel } from '@/lib/ui-labels'

type User = { id: number; email: string; display_name: string; status: string; roles: string[]; permissions: string[] }
type UserList = { items: User[]; total: number }
const inputClass = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50'
const cardClass = 'rounded-xl border border-border bg-card p-6 shadow-sm'
const roleOptions = [
  ['Administrator', 'Administrador'],
  ['Nurse', 'Enfermero/a'],
  ['Administrative staff', 'Personal administrativo'],
] as const

export function UsersPage() {
  const [users, setUsers] = useState<User[]>([])
  const [form, setForm] = useState({ email: '', display_name: '', password: '', roles: '' })
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [createOpen, setCreateOpen] = useState(false)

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
        body: JSON.stringify({ ...form, roles: form.roles.split(',').map((role) => roleKey(role.trim())).filter(Boolean) }),
      })
      setUsers((current) => [created, ...current])
      setForm({ email: '', display_name: '', password: '', roles: '' })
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
    <main className="mx-auto max-w-6xl space-y-8 px-6 py-10 text-foreground">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-muted-foreground">Administración</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight">Usuarios y roles</h1>
          <p className="mt-1 text-muted-foreground">Administrá las cuentas; el backend mantiene la autoridad sobre los permisos.</p>
        </div>
        <Button className="h-9 gap-2 px-3" onClick={() => setCreateOpen(true)}><Plus className="size-4" aria-hidden="true" />Crear usuario</Button>
      </header>
      {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Crear usuario</DialogTitle>
            <DialogDescription>Completá los datos de la cuenta y asigná sus roles.</DialogDescription>
          </DialogHeader>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={createUser}>
            <label>Correo electrónico<input className={inputClass} type="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })}/></label>
            <label>Nombre visible<input className={inputClass} required value={form.display_name} onChange={(event) => setForm({ ...form, display_name: event.target.value })}/></label>
            <label>Contraseña<input className={inputClass} type="password" minLength={8} required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })}/></label>
            <label className="block">Rol<Select value={form.roles} onValueChange={(value) => setForm({ ...form, roles: value ?? '' })}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná un rol" /></SelectTrigger><SelectContent>{roleOptions.map(([value, label]) => <SelectItem key={value} value={label}>{label}</SelectItem>)}</SelectContent></Select></label>
            <div className="flex justify-end gap-2 sm:col-span-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancelar</Button>
              <Button type="submit">Crear usuario</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
      <section className={cardClass}>
        <div className="mb-4 border-b border-border pb-3"><h2 className="text-base font-semibold">Cuentas ({users.length})</h2><p className="mt-1 text-sm text-muted-foreground">Administrá las cuentas registradas.</p></div>
        {loading ? <p className="text-muted-foreground">Cargando usuarios…</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground"><tr className="hover:bg-transparent"><th className="h-10 px-3">Nombre</th><th className="px-3">Correo</th><th className="px-3">Roles</th><th className="px-3">Estado</th><th className="px-3" /></tr></thead><tbody>{users.map((user) => <tr className="border-b border-border transition-colors hover:bg-muted/50" key={user.id}><td className="px-3 py-3 font-medium">{user.display_name}</td><td className="px-3 py-3">{user.email}</td><td className="px-3 py-3">{user.roles.map(roleLabel).join(', ') || '—'}</td><td className="px-3 py-3">{statusLabel(user.status)}</td><td className="px-3 py-3 text-right">{user.status === 'active' && <Button variant="destructive" size="sm" type="button" onClick={() => void deactivateUser(user)}>Desactivar</Button>}</td></tr>)}</tbody></table></div>}
      </section>
    </main>
  )
}
