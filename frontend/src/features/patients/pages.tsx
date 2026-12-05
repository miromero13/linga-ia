import { useEffect, useState } from 'react'
import { Download, Eye, Plus } from 'lucide-react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { DatePickerField } from '@/components/ui/date-picker-field'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { apiRequest } from '@/lib/api-client'
import { downloadPdfReport } from '@/lib/pdf-report'
import { statusLabel } from '@/lib/ui-labels'
import { useAuthStore } from '@/stores/auth-store'

type Patient = { id: number; identity_type: string; identity_number: string; first_name: string; last_name: string; birth_date: string; sex: string; phone: string | null; origin: string; maternal_language: string; background: string | null; status: string }
type PatientList = { items: Patient[]; total: number }
const maternalLanguages = [
  { value: 'Quechua', label: 'Quechua', enabled: true },
  { value: 'Aymara', label: 'Aymara', enabled: false },
  { value: 'Guaraní', label: 'Guaraní', enabled: false },
] as const
const emptyPatient = { identity_type: '', identity_number: '', first_name: '', last_name: '', birth_date: '', sex: '', phone: '', origin: '', maternal_language: 'Quechua', background: '' }
const inputClass = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50'
const searchInputClass = 'h-9 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50 sm:w-72'
const cardClass = 'rounded-xl border border-border bg-card p-6 shadow-sm'

export function PatientsPage() {
  const [patients, setPatients] = useState<Patient[]>([])
  const [search, setSearch] = useState('')
  const [form, setForm] = useState(emptyPatient)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const currentUser = useAuthStore((state) => state.user)
  const canViewPatientDetails = currentUser?.permissions.includes('patients:details') ?? false

  function exportReport() {
    downloadPdfReport({
      filenamePrefix: 'reporte-pacientes',
      title: 'Reporte de Pacientes',
      subtitle: 'Directorio de pacientes registrados en LingaIA',
      generatedBy: currentUser?.display_name || currentUser?.email,
      filterSummary: search.trim() ? `Filtro de búsqueda: "${search.trim()}"` : 'Todos los pacientes registrados',
      kpis: [
        { label: 'Total pacientes', value: patients.length },
        { label: 'Activos', value: patients.filter((item) => item.status === 'active').length },
        { label: 'Lengua Quechua', value: patients.filter((item) => /quechua/i.test(item.maternal_language)).length },
      ],
      sections: [
        {
          title: 'Listado de pacientes',
          columns: [
            { header: 'Paciente', widthWeight: 2.2 },
            { header: 'Documento', widthWeight: 1.6 },
            { header: 'Lengua', widthWeight: 1.1 },
            { header: 'Origen', widthWeight: 1.4 },
            { header: 'Sexo', widthWeight: 0.9 },
            { header: 'Estado', widthWeight: 0.9 },
          ],
          rows: patients.map((item) => [
            `${item.first_name} ${item.last_name}`.trim(),
            `${item.identity_type}: ${item.identity_number}`,
            item.maternal_language,
            item.origin,
            item.sex,
            statusLabel(item.status),
          ]),
          emptyMessage: 'No se encontraron pacientes registrados.',
        },
      ],
    })
  }

  async function loadPatients(term = search) {
    setLoading(true); setError(null)
    try {
      const query = new URLSearchParams()
      if (term.trim()) query.set('search', term.trim())
      const result = await apiRequest<PatientList>(`/patients${query.size ? `?${query}` : ''}`)
      setPatients(result.items)
    } catch (err) { setError(err instanceof Error ? err.message : 'No se pudieron cargar los pacientes.') }
    finally { setLoading(false) }
  }
  useEffect(() => { void loadPatients('') }, [])

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(null)
    if (!form.birth_date) { setError('Seleccioná la fecha de nacimiento.'); return }
    try {
      const created = await apiRequest<Patient>('/patients', { method: 'POST', body: JSON.stringify({ ...form, phone: form.phone || null, background: form.background || null }) })
      setPatients((current) => [created, ...current]); setForm(emptyPatient); setCreateOpen(false)
    } catch (err) { setError(err instanceof Error ? err.message : 'No se pudo registrar el paciente.') }
  }
  const set = (key: keyof typeof emptyPatient) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setForm((current) => ({ ...current, [key]: event.target.value }))

  return <main className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
    <header className="flex flex-wrap items-end justify-between gap-4"><div><h1 className="mt-1 text-xl font-semibold tracking-tight">Pacientes</h1><p className="mt-1 text-muted-foreground">Buscá por identidad y lengua, o registrá un paciente.</p></div><div className="flex flex-wrap gap-2"><Button variant="outline" className="h-9 gap-2 px-3" type="button" onClick={exportReport}><Download className="size-4" aria-hidden="true" />Descargar reporte</Button><Button className="h-9 gap-2 px-3" onClick={() => setCreateOpen(true)}><Plus className="size-4" aria-hidden="true" />Crear paciente</Button></div></header>
    {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
    <Dialog open={createOpen} onOpenChange={setCreateOpen}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Crear paciente</DialogTitle>
          <DialogDescription>Completá los datos de identidad y contexto del paciente.</DialogDescription>
        </DialogHeader>
        {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={register}>
          <label>Tipo de documento<input className={inputClass} required maxLength={40} value={form.identity_type} onChange={set('identity_type')}/></label><label>Número de documento<input className={inputClass} required maxLength={100} value={form.identity_number} onChange={set('identity_number')}/></label><label>Nombre<input className={inputClass} required maxLength={100} value={form.first_name} onChange={set('first_name')}/></label><label>Apellido<input className={inputClass} required maxLength={100} value={form.last_name} onChange={set('last_name')}/></label><label className="block">Fecha de nacimiento<DatePickerField value={form.birth_date} onChange={(value) => setForm((current) => ({ ...current, birth_date: value }))} placeholder="Seleccioná una fecha" /></label><label>Sexo<input className={inputClass} required maxLength={30} value={form.sex} onChange={set('sex')}/></label><label>Teléfono<input className={inputClass} maxLength={40} value={form.phone} onChange={set('phone')}/></label><label>Origen<input className={inputClass} required maxLength={160} value={form.origin} onChange={set('origin')}/></label><label className="block">Lengua materna<Select value={form.maternal_language} onValueChange={(value) => { if (value && maternalLanguages.some((option) => option.value === value && option.enabled)) setForm((current) => ({ ...current, maternal_language: value })) }}><SelectTrigger aria-label="Lengua materna" className="mt-1 !h-10 w-full"><SelectValue>{form.maternal_language}</SelectValue></SelectTrigger><SelectContent>{maternalLanguages.map((option) => <SelectItem key={option.value} value={option.value} disabled={!option.enabled}>{option.enabled ? option.label : `${option.label} (Próximamente)`}</SelectItem>)}</SelectContent></Select></label><label>Antecedentes<textarea className={`${inputClass} min-h-24`} maxLength={2000} value={form.background} onChange={set('background')}/></label>
          <div className="flex justify-end gap-2 sm:col-span-2"><Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancelar</Button><Button type="submit">Crear paciente</Button></div>
        </form>
      </DialogContent>
    </Dialog>
    <section className={`${cardClass} space-y-4`}><div className="flex flex-col gap-3 border-b border-border pb-3 sm:flex-row sm:items-center sm:justify-between"><div><h2 className="text-base font-semibold">Directorio de pacientes</h2><p className="mt-1 text-sm text-muted-foreground">Consultá los pacientes registrados.</p></div><form className="flex w-full gap-2 sm:w-auto" onSubmit={(e) => { e.preventDefault(); void loadPatients() }}><input aria-label="Buscar pacientes" className={searchInputClass} value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Nombre o número de documento"/><Button className="h-9 px-3" type="submit">Buscar</Button></form></div>
      {loading ? <p className="text-muted-foreground">Cargando pacientes…</p> : patients.length ? <ul className="divide-y divide-border">{patients.map((patient) => <li className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between" key={patient.id}><div><strong>{patient.first_name} {patient.last_name}</strong><span className="ml-3 text-muted-foreground">{patient.identity_type}: {patient.identity_number} · {patient.maternal_language}</span></div>{canViewPatientDetails && <Button className="w-full sm:w-auto" variant="outline" size="sm" render={<Link to={`/patients/${patient.id}`} />}><Eye className="size-4" aria-hidden="true" />Ver datos</Button>}</li>)}</ul> : <p className="text-muted-foreground">No se encontraron pacientes.</p>}
    </section>
  </main>
}
