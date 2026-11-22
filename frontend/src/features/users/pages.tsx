import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { apiRequest } from '@/lib/api-client'

type User = { id: number; email: string; display_name: string; status: string; roles: string[]; permissions: string[] }
type UserList = { items: User[]; total: number }
const inputClass = 'mt-1 w-full rounded-lg border border-slate-600 bg-slate-950 px-3 py-2 text-slate-100'

export function UsersPage() {
  const [users, setUsers] = useState<User[]>([])
  const [form, setForm] = useState({ email: '', display_name: '', password: '', roles: '' })
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  async function loadUsers() {
    setLoading(true)
    try {
      const result = await apiRequest<UserList>('/users')
      setUsers(result.items)
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to load users.')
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
        body: JSON.stringify({
          ...form,
          roles: form.roles.split(',').map((role) => role.trim()).filter(Boolean),
        }),
      })
      setUsers((current) => [created, ...current])
      setForm({ email: '', display_name: '', password: '', roles: '' })
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to create user.')
    }
  }

  async function deactivateUser(user: User) {
    try {
      await apiRequest<void>(`/users/${user.id}/deactivate`, { method: 'POST' })
      setUsers((current) => current.map((item) => item.id === user.id ? { ...item, status: 'inactive' } : item))
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to deactivate user.')
    }
  }

  return (
    <main className="mx-auto max-w-6xl space-y-8 px-6 py-10 text-slate-100">
      <header><p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-300">Administration</p><h1 className="mt-2 text-3xl font-semibold">Users and roles</h1><p className="mt-2 text-slate-400">Manage accounts while the backend remains authoritative for permissions.</p></header>
      {error && <p role="alert" className="rounded-lg border border-red-400/40 bg-red-950/40 px-3 py-2 text-sm text-red-200">{error}</p>}
      <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6"><h2 className="mb-4 text-xl font-semibold">Create user</h2><form className="grid gap-4 sm:grid-cols-2" onSubmit={createUser}>
        <label>Email<input className={inputClass} type="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })}/></label>
        <label>Display name<input className={inputClass} required value={form.display_name} onChange={(event) => setForm({ ...form, display_name: event.target.value })}/></label>
        <label>Password<input className={inputClass} type="password" minLength={8} required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })}/></label>
        <label>Roles<input className={inputClass} placeholder="Nurse, Physician" value={form.roles} onChange={(event) => setForm({ ...form, roles: event.target.value })}/></label>
        <button className="rounded-lg bg-cyan-300 px-4 py-2 font-semibold text-slate-950 sm:col-span-2" type="submit">Create user</button>
      </form></section>
      <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6"><h2 className="mb-4 text-xl font-semibold">Accounts ({users.length})</h2>
        {loading ? <p className="text-slate-400">Loading users…</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-slate-700 text-slate-400"><tr><th className="py-3">Name</th><th>Email</th><th>Roles</th><th>Status</th><th /></tr></thead><tbody>{users.map((user) => <tr className="border-b border-slate-800" key={user.id}><td className="py-3">{user.display_name}</td><td>{user.email}</td><td>{user.roles.join(', ') || '—'}</td><td>{user.status}</td><td className="text-right">{user.status === 'active' && <button className="rounded border border-red-400/50 px-2 py-1 text-red-200" type="button" onClick={() => void deactivateUser(user)}>Deactivate</button>}</td></tr>)}</tbody></table></div>}
      </section>
    </main>
  )
}
