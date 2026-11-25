import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { Button } from '@/components/ui/button'

type Patient = { id: number; first_name: string; last_name: string }
type Staff = { id: number; full_name: string }
type Consultation = { id: number; patient_id: number; staff_id: number; diagnosis: string; prescription: string | null; evolution: string | null; created_at: string }
const input = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 text-sm'

export function ConsultationsPage() {
  const canRead = useAuthStore((state) => state.user?.permissions.includes('consultations:read') ?? false)
  const canWrite = useAuthStore((state) => state.user?.permissions.includes('consultations:write') ?? false)
  const [patients, setPatients] = useState<Patient[]>([])
  const [staff, setStaff] = useState<Staff[]>([])
  const [patientId, setPatientId] = useState('')
  const [history, setHistory] = useState<Consultation[]>([])
  const [diagnosis, setDiagnosis] = useState('')
  const [prescription, setPrescription] = useState('')
  const [evolution, setEvolution] = useState('')
  const [staffId, setStaffId] = useState('')
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    if (!canRead) return
    void Promise.all([apiRequest<{items: Patient[]}>('/patients'), apiRequest<{items: Staff[]}>('/staff')]).then(([p, s]) => { setPatients(p.items); setStaff(s.items); if (p.items[0]) setPatientId(String(p.items[0].id)); if (s.items[0]) setStaffId(String(s.items[0].id)) }).catch((e: unknown) => setError(e instanceof Error ? e.message : 'No se pudieron cargar los registros.'))
  }, [canRead])
  useEffect(() => { if (!canRead || !patientId) { setHistory([]); return } void apiRequest<Consultation[]>(`/consultations/patients/${patientId}/consultations`).then(setHistory).catch((e: unknown) => setError(e instanceof Error ? e.message : 'No se pudo cargar el historial.')) }, [canRead, patientId])
  async function submit(event: FormEvent) { event.preventDefault(); setError(null); try { const item = await apiRequest<Consultation>('/consultations', { method: 'POST', body: JSON.stringify({ patient_id: Number(patientId), staff_id: Number(staffId), diagnosis, prescription: prescription || null, evolution: evolution || null }) }); setHistory((items) => [item, ...items]); setDiagnosis(''); setPrescription(''); setEvolution('') } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo guardar la consulta.') } }
  if (!canRead) return <main className="mx-auto max-w-5xl p-8"><h1 className="text-xl font-semibold">Acceso denegado</h1><p>Tu cuenta no tiene permiso para consultar historiales.</p></main>
  return <main className="mx-auto max-w-5xl space-y-6 p-8 text-foreground"><header><h1 className="text-2xl font-semibold">Consultas e historial clínico</h1><p className="text-muted-foreground">Diagnósticos, recetas y evolución por paciente.</p></header>{error && <p role="alert" className="text-destructive">{error}</p>}<label>Paciente<select className={input} aria-label="Paciente" value={patientId} onChange={(e) => setPatientId(e.target.value)}>{patients.map(p => <option key={p.id} value={p.id}>{p.first_name} {p.last_name}</option>)}</select></label><section className="space-y-3"><h2 className="text-lg font-medium">Historial</h2>{history.length ? history.map(c => <article className="rounded-lg border p-4" key={c.id}><p className="text-sm text-muted-foreground">{new Date(c.created_at).toLocaleString()}</p><p><strong>Diagnóstico:</strong> {c.diagnosis}</p><p><strong>Receta:</strong> {c.prescription || 'Sin receta'}</p><p><strong>Evolución:</strong> {c.evolution || 'Sin indicaciones adicionales'}</p></article>) : <p>No hay consultas registradas.</p>}</section>{canWrite && <form className="space-y-3 rounded-lg border p-4" onSubmit={submit}><h2 className="text-lg font-medium">Registrar consulta</h2><label>Profesional<select className={input} aria-label="Profesional" required value={staffId} onChange={e => setStaffId(e.target.value)}>{staff.map(s => <option key={s.id} value={s.id}>{s.full_name}</option>)}</select></label><label>Diagnóstico<textarea className={`${input} h-24`} required value={diagnosis} onChange={e => setDiagnosis(e.target.value)}/></label><label>Receta<textarea className={`${input} h-20`} value={prescription} onChange={e => setPrescription(e.target.value)}/></label><label>Evolución e indicaciones<textarea className={`${input} h-20`} value={evolution} onChange={e => setEvolution(e.target.value)}/></label><Button type="submit" disabled={!patientId || !staffId}>Guardar consulta</Button></form>}</main>
}
