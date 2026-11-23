import { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import type { FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { DateTimePickerField } from '@/components/ui/date-picker-field'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { apiRequest } from '@/lib/api-client'

type Patient = { id: number; first_name: string; last_name: string; identity_number: string }
type Vital = { id: number; patient_id: number; recorded_at: string; temperature_c: number; heart_rate_bpm: number; respiratory_rate: number; systolic_bp: number; diastolic_bp: number; oxygen_saturation: number; notes: string | null }
const blank = { recorded_at: new Date().toISOString().slice(0, 16), temperature_c: '', heart_rate_bpm: '', respiratory_rate: '', systolic_bp: '', diastolic_bp: '', oxygen_saturation: '', notes: '' }
const inputClass = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50'
const cardClass = 'rounded-xl border border-border bg-card p-6 shadow-sm'

export function VitalsPage() {
  const [patients, setPatients] = useState<Patient[]>([]); const [patientId, setPatientId] = useState(''); const [vitals, setVitals] = useState<Vital[]>([]); const [form, setForm] = useState(blank); const [error, setError] = useState<string | null>(null); const [createOpen, setCreateOpen] = useState(false)
  useEffect(() => { void apiRequest<{ items: Patient[] }>('/patients').then((result) => { setPatients(result.items); if (result.items[0]) setPatientId(String(result.items[0].id)) }).catch((err: unknown) => setError(err instanceof Error ? err.message : 'No se pudieron cargar los pacientes.')) }, [])
  useEffect(() => { if (!patientId) { setVitals([]); return } void apiRequest<Vital[]>(`/patients/${patientId}/vitals`).then(setVitals).catch((err: unknown) => setError(err instanceof Error ? err.message : 'No se pudieron cargar los signos vitales.')) }, [patientId])
  const set = (key: keyof typeof blank) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm((current) => ({ ...current, [key]: event.target.value }))
  async function record(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(null)
    const systolic = Number(form.systolic_bp), diastolic = Number(form.diastolic_bp)
    if (!patientId || systolic <= diastolic) { setError('Seleccioná un paciente y asegurate de que la presión diastólica sea menor que la sistólica.'); return }
    const payload = { ...form, recorded_at: new Date(form.recorded_at).toISOString(), temperature_c: Number(form.temperature_c), heart_rate_bpm: Number(form.heart_rate_bpm), respiratory_rate: Number(form.respiratory_rate), systolic_bp: systolic, diastolic_bp: diastolic, oxygen_saturation: Number(form.oxygen_saturation), notes: form.notes || null }
    try { const created = await apiRequest<Vital>(`/patients/${patientId}/vitals`, { method: 'POST', body: JSON.stringify(payload) }); setVitals((current) => [created, ...current]); setForm(blank); setCreateOpen(false) }
    catch (err) { setError(err instanceof Error ? err.message : 'No se pudieron registrar los signos vitales.') }
  }
  return <main className="mx-auto max-w-6xl space-y-8 px-6 py-10 text-foreground"><header className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-sm font-semibold uppercase tracking-[0.2em] text-muted-foreground">Registros clínicos</p><h1 className="mt-1 text-xl font-semibold tracking-tight">Signos vitales</h1><p className="mt-1 text-muted-foreground">Revisá y registrá las mediciones de un paciente.</p></div><Button className="h-9 gap-2 px-3" onClick={() => setCreateOpen(true)}><Plus className="size-4" aria-hidden="true" />Registrar signos vitales</Button></header>
    {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
    <Dialog open={createOpen} onOpenChange={setCreateOpen}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Registrar signos vitales</DialogTitle>
          <DialogDescription>Registrá una medición del paciente. Puede haber varias mediciones en la misma fecha.</DialogDescription>
        </DialogHeader>
        {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={record}><label className="block sm:col-span-2">Paciente<Select value={patientId} onValueChange={(value) => setPatientId(value ?? '')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná un paciente" /></SelectTrigger><SelectContent>{patients.length ? patients.map((p) => <SelectItem key={p.id} value={String(p.id)}>{p.first_name} {p.last_name} — {p.identity_number}</SelectItem>) : <p className="px-2 py-3 text-sm text-muted-foreground">No hay pacientes disponibles.</p>}</SelectContent></Select></label><label className="block sm:col-span-2">Fecha y hora de la medición<DateTimePickerField value={form.recorded_at} onChange={(value) => setForm((current) => ({ ...current, recorded_at: value }))} placeholder="Seleccioná fecha y hora" /></label><label>Temperatura (°C)<input className={inputClass} type="number" min="25" max="45" step="0.1" required value={form.temperature_c} onChange={set('temperature_c')}/></label><label>Frecuencia cardíaca (lpm)<input className={inputClass} type="number" min="20" max="250" required value={form.heart_rate_bpm} onChange={set('heart_rate_bpm')}/></label><label>Frecuencia respiratoria (/min)<input className={inputClass} type="number" min="5" max="80" required value={form.respiratory_rate} onChange={set('respiratory_rate')}/></label><label>Presión sistólica<input className={inputClass} type="number" min="40" max="300" required value={form.systolic_bp} onChange={set('systolic_bp')}/></label><label>Presión diastólica<input className={inputClass} type="number" min="20" max="200" required value={form.diastolic_bp} onChange={set('diastolic_bp')}/></label><label>Saturación de oxígeno (%)<input className={inputClass} type="number" min="0" max="100" step="0.1" required value={form.oxygen_saturation} onChange={set('oxygen_saturation')}/></label><label>Notas<textarea className={`${inputClass} min-h-24`} maxLength={1000} value={form.notes} onChange={set('notes')}/></label><div className="flex justify-end gap-2 sm:col-span-2"><Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancelar</Button><Button type="submit">Registrar signos vitales</Button></div></form>
      </DialogContent>
    </Dialog>
    <section className={cardClass}><div className="mb-4 flex flex-col gap-3 border-b border-border pb-3 sm:flex-row sm:items-end sm:justify-between"><div><h2 className="text-base font-semibold">Mediciones registradas</h2><p className="mt-1 text-sm text-muted-foreground">Seleccioná un paciente para consultar su historial.</p></div><label className="block w-full sm:w-72">Paciente<Select value={patientId} onValueChange={(value) => setPatientId(value ?? '')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná un paciente" /></SelectTrigger><SelectContent>{patients.map((p) => <SelectItem key={p.id} value={String(p.id)}>{p.first_name} {p.last_name} — {p.identity_number}</SelectItem>)}</SelectContent></Select></label></div>{vitals.length ? <ul className="divide-y divide-border">{vitals.map((v) => <li className="py-3" key={v.id}><strong>{new Date(v.recorded_at).toLocaleString()}</strong><p className="text-muted-foreground">Temperatura {v.temperature_c} °C · Pulso {v.heart_rate_bpm} lpm · Respiración {v.respiratory_rate}/min · Presión arterial {v.systolic_bp}/{v.diastolic_bp} · SpO₂ {v.oxygen_saturation}%</p>{v.notes && <p className="text-sm text-muted-foreground">{v.notes}</p>}</li>)}</ul> : <p className="mt-3 text-muted-foreground">No hay registros de signos vitales para este paciente.</p>}</section>
  </main>
}
