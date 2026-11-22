import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { apiRequest } from '@/lib/api-client'

type Patient = { id: number; identity_type: string; identity_number: string; first_name: string; last_name: string; birth_date: string; sex: string; phone: string | null; origin: string; maternal_language: string; background: string | null; status: string }
type PatientList = { items: Patient[]; total: number }
const emptyPatient = { identity_type: '', identity_number: '', first_name: '', last_name: '', birth_date: '', sex: '', phone: '', origin: '', maternal_language: '', background: '' }
const inputClass = 'mt-1 w-full rounded-lg border border-slate-600 bg-slate-950 px-3 py-2 text-slate-100'

export function PatientsPage() {
  const [patients, setPatients] = useState<Patient[]>([])
  const [search, setSearch] = useState('')
  const [form, setForm] = useState(emptyPatient)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function loadPatients(term = search) {
    setLoading(true); setError(null)
    try {
      const query = new URLSearchParams()
      if (term.trim()) query.set('search', term.trim())
      const result = await apiRequest<PatientList>(`/patients${query.size ? `?${query}` : ''}`)
      setPatients(result.items)
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to load patients.') }
    finally { setLoading(false) }
  }
  useEffect(() => { void loadPatients('') }, [])

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(null)
    try {
      const created = await apiRequest<Patient>('/patients', { method: 'POST', body: JSON.stringify({ ...form, phone: form.phone || null, background: form.background || null }) })
      setPatients((current) => [created, ...current]); setForm(emptyPatient)
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to register patient.') }
  }
  const set = (key: keyof typeof emptyPatient) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setForm((current) => ({ ...current, [key]: event.target.value }))

  return <main className="mx-auto max-w-6xl space-y-8 px-6 py-10 text-slate-100">
    <header><p className="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-300">Clinical records</p><h1 className="mt-2 text-3xl font-semibold">Patients</h1><p className="mt-2 text-slate-400">Search patient identity and language information, or register a patient.</p></header>
    {error && <p role="alert" className="rounded-lg border border-red-400/40 bg-red-950/40 px-3 py-2 text-sm text-red-200">{error}</p>}
    <section className="space-y-4 rounded-2xl border border-slate-700 bg-slate-900 p-6"><h2 className="text-xl font-semibold">Patient directory</h2><form className="flex gap-3" onSubmit={(e) => { e.preventDefault(); void loadPatients() }}><input aria-label="Search patients" className={inputClass} value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name or identity number"/><button className="rounded-lg bg-cyan-300 px-4 py-2 font-semibold text-slate-950" type="submit">Search</button></form>
      {loading ? <p className="text-slate-400">Loading patients…</p> : patients.length ? <ul className="divide-y divide-slate-700">{patients.map((patient) => <li className="py-3" key={patient.id}><strong>{patient.first_name} {patient.last_name}</strong><span className="ml-3 text-slate-400">{patient.identity_type}: {patient.identity_number} · {patient.maternal_language}</span></li>)}</ul> : <p className="text-slate-400">No patients found.</p>}
    </section>
    <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6"><h2 className="mb-4 text-xl font-semibold">Register patient</h2><form className="grid gap-4 sm:grid-cols-2" onSubmit={register}>
      <label>Identity type<input className={inputClass} required maxLength={40} value={form.identity_type} onChange={set('identity_type')}/></label><label>Identity number<input className={inputClass} required maxLength={100} value={form.identity_number} onChange={set('identity_number')}/></label><label>First name<input className={inputClass} required maxLength={100} value={form.first_name} onChange={set('first_name')}/></label><label>Last name<input className={inputClass} required maxLength={100} value={form.last_name} onChange={set('last_name')}/></label><label>Birth date<input className={inputClass} type="date" required value={form.birth_date} onChange={set('birth_date')}/></label><label>Sex<input className={inputClass} required maxLength={30} value={form.sex} onChange={set('sex')}/></label><label>Phone<input className={inputClass} maxLength={40} value={form.phone} onChange={set('phone')}/></label><label>Origin<input className={inputClass} required maxLength={160} value={form.origin} onChange={set('origin')}/></label><label>Maternal language<input className={inputClass} required maxLength={100} value={form.maternal_language} onChange={set('maternal_language')}/></label><label>Background<textarea className={inputClass} maxLength={2000} value={form.background} onChange={set('background')}/></label><button className="rounded-lg bg-cyan-300 px-4 py-2 font-semibold text-slate-950 sm:col-span-2" type="submit">Register patient</button>
    </form></section>
  </main>
}
