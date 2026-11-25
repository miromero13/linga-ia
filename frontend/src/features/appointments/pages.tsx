import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { Button } from '@/components/ui/button'

type Appointment = { id: number; patient_id: number; physician_id: number; starts_at: string; reason: string; status: string }
type Patient = { id: number; first_name: string; last_name: string }
type Staff = { id: number; full_name: string }
const input = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm'

export function AppointmentsPage() {
  const canRead = useAuthStore((state) => state.user?.permissions.includes('appointments:read') ?? false)
  const canWrite = useAuthStore((state) => state.user?.permissions.includes('appointments:write') ?? false)
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [patients, setPatients] = useState<Patient[]>([])
  const [staff, setStaff] = useState<Staff[]>([])
  const [patientId, setPatientId] = useState('')
  const [physicianId, setPhysicianId] = useState('')
  const [startsAt, setStartsAt] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  async function load() { try { setAppointments(await apiRequest<Appointment[]>('/appointments')) } catch (e) { setError(e instanceof Error ? e.message : 'No se pudieron cargar las citas.') } }
  useEffect(() => { if (!canRead) return; void load(); void Promise.all([apiRequest<{items: Patient[]}>('/patients'), apiRequest<{items: Staff[]}>('/staff')]).then(([p,s]) => { setPatients(p.items); setStaff(s.items); if (p.items[0]) setPatientId(String(p.items[0].id)); if (s.items[0]) setPhysicianId(String(s.items[0].id)) }).catch(e => setError(e instanceof Error ? e.message : 'No se pudieron cargar los datos.')) }, [canRead])
  async function schedule(event: FormEvent) { event.preventDefault(); setError(null); try { const a = await apiRequest<Appointment>('/appointments', { method: 'POST', body: JSON.stringify({ patient_id: Number(patientId), physician_id: Number(physicianId), starts_at: new Date(startsAt).toISOString(), reason }) }); setAppointments(items => [...items, a].sort((x,y) => x.starts_at.localeCompare(y.starts_at))); setReason(''); setStartsAt('') } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo programar la cita.') } }
  async function reschedule(item: Appointment) { const value = window.prompt('Nueva fecha y hora', item.starts_at.slice(0,16)); if (!value) return; setError(null); try { const updated = await apiRequest<Appointment>(`/appointments/${item.id}`, { method: 'PATCH', body: JSON.stringify({ starts_at: new Date(value).toISOString() }) }); setAppointments(items => items.map(a => a.id === item.id ? updated : a).sort((x,y) => x.starts_at.localeCompare(y.starts_at))) } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo reprogramar la cita.') } }
  async function cancel(item: Appointment) { setError(null); try { const updated = await apiRequest<Appointment>(`/appointments/${item.id}/cancel`, { method: 'POST' }); setAppointments(items => items.map(a => a.id === item.id ? updated : a)) } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo cancelar la cita.') } }
  if (!canRead) return <main className="mx-auto max-w-5xl p-8"><h1 className="text-xl font-semibold">Acceso denegado</h1><p>Tu cuenta no tiene permiso para consultar las citas.</p></main>
  return <main className="mx-auto max-w-5xl space-y-6 p-8 text-foreground"><header><h1 className="text-2xl font-semibold">Citas</h1><p className="text-muted-foreground">Programación y seguimiento para usuarios internos autorizados.</p></header>{error && <p role="alert" className="text-destructive">{error}</p>}<section className="space-y-3"><h2 className="text-lg font-medium">Agenda</h2>{appointments.map(a => { const patient = patients.find(p => p.id === a.patient_id); const clinician = staff.find(s => s.id === a.physician_id); return <article key={a.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-4"><div><p><Link className="underline" to="/patients">{patient ? `${patient.first_name} ${patient.last_name}` : `Paciente #${a.patient_id}`}</Link></p><p>{new Date(a.starts_at).toLocaleString()} · {clinician?.full_name || `Profesional #${a.physician_id}`}</p><p>{a.reason} · {a.status}</p></div>{canWrite && a.status === 'scheduled' && <div className="flex gap-2"><Button type="button" variant="outline" onClick={() => void reschedule(a)}>Reprogramar</Button><Button type="button" variant="destructive" onClick={() => void cancel(a)}>Cancelar cita</Button></div>}</article>})}{appointments.length === 0 && <p>No hay citas programadas.</p>}</section>{canWrite && <form className="space-y-3 rounded-lg border p-4" onSubmit={schedule}><h2 className="text-lg font-medium">Programar cita</h2><label>Paciente<select aria-label="Paciente" className={input} required value={patientId} onChange={e => setPatientId(e.target.value)}>{patients.map(p => <option key={p.id} value={p.id}>{p.first_name} {p.last_name}</option>)}</select></label><label>Profesional<select aria-label="Profesional" className={input} required value={physicianId} onChange={e => setPhysicianId(e.target.value)}>{staff.map(s => <option key={s.id} value={s.id}>{s.full_name}</option>)}</select></label><label>Fecha y hora<input aria-label="Fecha y hora" className={input} type="datetime-local" required value={startsAt} onChange={e => setStartsAt(e.target.value)}/></label><label>Motivo<input aria-label="Motivo" className={input} required maxLength={500} value={reason} onChange={e => setReason(e.target.value)}/></label><Button type="submit" disabled={!patientId || !physicianId}>Programar cita</Button></form>}</main>
}
