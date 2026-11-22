import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { apiRequest } from '@/lib/api-client'

type Staff = { id: number; user_id: number | null; full_name: string; position: string; specialty: string | null; status: string }
type StaffList = { items: Staff[]; total: number }
const inputClass = 'mt-1 w-full rounded-lg border border-slate-600 bg-slate-950 px-3 py-2 text-slate-100'

export function StaffPage() {
  const [staff, setStaff] = useState<Staff[]>([])
  const [search, setSearch] = useState('')
  const [form, setForm] = useState({ full_name: '', position: '', specialty: '', user_id: '' })
  const [error, setError] = useState<string | null>(null)

  async function loadStaff(term = search) {
    try {
      const query = term.trim() ? `?search=${encodeURIComponent(term.trim())}` : ''
      const result = await apiRequest<StaffList>(`/staff${query}`)
      setStaff(result.items)
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to load staff.')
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
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to create staff profile.')
    }
  }

  async function deactivateStaff(profile: Staff) {
    try {
      await apiRequest<void>(`/staff/${profile.id}/deactivate`, { method: 'POST' })
      setStaff((current) => current.map((item) => item.id === profile.id ? { ...item, status: 'inactive' } : item))
      setError(null)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to deactivate staff profile.')
    }
  }

  return (
    <main className="mx-auto max-w-6xl space-y-8 px-6 py-10 text-slate-100">
      <header><p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-300">Administration</p><h1 className="mt-2 text-3xl font-semibold">Medical staff</h1><p className="mt-2 text-slate-400">Maintain professional profiles and optional account links.</p></header>
      {error && <p role="alert" className="rounded-lg border border-red-400/40 bg-red-950/40 px-3 py-2 text-sm text-red-200">{error}</p>}
      <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6"><h2 className="mb-4 text-xl font-semibold">Register staff profile</h2><form className="grid gap-4 sm:grid-cols-2" onSubmit={createStaff}>
        <label>Full name<input className={inputClass} required value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })}/></label>
        <label>Position<input className={inputClass} required value={form.position} onChange={(event) => setForm({ ...form, position: event.target.value })}/></label>
        <label>Specialty<input className={inputClass} value={form.specialty} onChange={(event) => setForm({ ...form, specialty: event.target.value })}/></label>
        <label>User account ID<input className={inputClass} inputMode="numeric" value={form.user_id} onChange={(event) => setForm({ ...form, user_id: event.target.value })}/></label>
        <button className="rounded-lg bg-cyan-300 px-4 py-2 font-semibold text-slate-950 sm:col-span-2" type="submit">Register staff</button>
      </form></section>
      <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6"><div className="mb-4 flex flex-wrap items-end justify-between gap-3"><div><h2 className="text-xl font-semibold">Staff directory ({staff.length})</h2></div><form className="flex gap-2" onSubmit={(event) => { event.preventDefault(); void loadStaff() }}><input aria-label="Search staff" className={inputClass} value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name"/><button className="rounded-lg border border-slate-600 px-3 py-2" type="submit">Search</button></form></div><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-slate-700 text-slate-400"><tr><th className="py-3">Name</th><th>Position</th><th>Specialty</th><th>Status</th><th /></tr></thead><tbody>{staff.map((profile) => <tr className="border-b border-slate-800" key={profile.id}><td className="py-3">{profile.full_name}</td><td>{profile.position}</td><td>{profile.specialty || '—'}</td><td>{profile.status}</td><td className="text-right">{profile.status === 'active' && <button className="rounded border border-red-400/50 px-2 py-1 text-red-200" type="button" onClick={() => void deactivateStaff(profile)}>Deactivate</button>}</td></tr>)}</tbody></table></div></section>
    </main>
  )
}
