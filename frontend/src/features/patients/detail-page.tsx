import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowLeft, Eye, Plus } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { TranslatorButton } from '@/features/translator/translator-button'

type Patient = { id: number; identity_type: string; identity_number: string; first_name: string; last_name: string; birth_date: string; sex: string; phone: string | null; origin: string; maternal_language: string; background: string | null; status: string }
type Vital = { id: number; patient_id: number; recorded_at: string; temperature_c: number; heart_rate_bpm: number; respiratory_rate: number; systolic_bp: number; diastolic_bp: number; oxygen_saturation: number; notes: string | null }
type Consultation = { id: number; patient_id: number; staff_id: number; appointment_id: number | null; diagnosis: string; prescription: string | null; evolution: string | null; created_at: string }
type Appointment = { id: number; patient_id: number; patient_name: string; physician_id: number; physician_name: string; starts_at: string; reason: string; status: string; consultation_id: number | null; vital_sign_id: number | null }

const cardClass = 'rounded-xl border border-border bg-card p-6 shadow-sm'

export function PatientDetailPage() {
  const navigate = useNavigate()
  const { patientId: patientIdParam } = useParams<{ patientId: string }>()
  const patientId = Number(patientIdParam)
  const user = useAuthStore((state) => state.user)
  const permissions = user?.permissions ?? []
  const roles = user?.roles ?? []
  const canReadVitals = permissions.includes('vitals:read')
  const canReadConsultations = permissions.includes('consultations:read')
  const canReadAppointments = permissions.includes('appointments:read')
  const canWriteConsultations = permissions.includes('consultations:write') && roles.includes('Physician')
  const [patient, setPatient] = useState<Patient | null>(null)
  const [vitals, setVitals] = useState<Vital[]>([])
  const [consultations, setConsultations] = useState<Consultation[]>([])
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [selectedVital, setSelectedVital] = useState<Vital | null>(null)
  const [consultationDialogOpen, setConsultationDialogOpen] = useState(false)
  const [appointmentId, setAppointmentId] = useState('')
  const [diagnosis, setDiagnosis] = useState('')
  const [prescription, setPrescription] = useState('')
  const [evolution, setEvolution] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  async function loadPatient() {
    const result = await apiRequest<Patient>(`/patients/${patientId}`)
    setPatient(result)
  }

  async function loadVitals() {
    if (!canReadVitals) return
    setVitals(await apiRequest<Vital[]>(`/patients/${patientId}/vitals`))
  }

  async function loadConsultations() {
    if (!canReadConsultations) return
    setConsultations(await apiRequest<Consultation[]>(`/consultations/patients/${patientId}/consultations`))
  }

  async function loadAppointments() {
    if (!canReadAppointments) return
    setAppointments(await apiRequest<Appointment[]>(`/appointments?patient_id=${patientId}`))
  }

  useEffect(() => {
    if (!Number.isInteger(patientId) || patientId <= 0) {
      setError('El paciente solicitado no es válido.')
      setLoading(false)
      return
    }
    setLoading(true)
    void Promise.all([loadPatient(), loadVitals(), loadConsultations(), loadAppointments()])
      .then(() => setError(null))
      .catch((requestError: unknown) => setError(requestError instanceof Error ? requestError.message : 'No se pudieron cargar los datos del paciente.'))
      .finally(() => setLoading(false))
  }, [patientId, canReadVitals, canReadConsultations, canReadAppointments])


  function openConsultationDialog() {
    const availableAppointment = appointments.find((appointment) => appointment.status === 'ready_for_consultation' && appointment.consultation_id === null)
    setAppointmentId(availableAppointment ? String(availableAppointment.id) : '')
    setDiagnosis('')
    setPrescription('')
    setEvolution('')
    setError(null)
    setConsultationDialogOpen(true)
  }

  async function createConsultation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    try {
      const consultation = await apiRequest<Consultation>('/consultations', {
        method: 'POST',
        body: JSON.stringify({ appointment_id: Number(appointmentId), patient_id: patientId, staff_id: appointments.find((appointment) => appointment.id === Number(appointmentId))?.physician_id, diagnosis, prescription: prescription || null, evolution: evolution || null }),
      })
      setConsultations((current) => [consultation, ...current])
      setAppointments((current) => current.map((appointment) => appointment.id === Number(appointmentId) ? { ...appointment, consultation_id: consultation.id, status: 'completed' } : appointment))
      setConsultationDialogOpen(false)
      navigate('/appointments')
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudo guardar la consulta.')
    }
  }

  if (loading) return <main className="mx-2 w-auto px-6 py-10 text-foreground"><p className="text-muted-foreground">Cargando datos del paciente…</p></main>
  if (!patient) return <main className="mx-2 w-auto space-y-4 px-6 py-10 text-foreground"><Button variant="outline" type="button" onClick={() => navigate('/patients')}><ArrowLeft className="size-4" aria-hidden="true" />Volver a pacientes</Button><p role="alert" className="text-destructive">{error || 'No se encontró el paciente.'}</p></main>

  return (
    <main className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
      <Button variant="outline" type="button" onClick={() => navigate('/patients')}><ArrowLeft className="size-4" aria-hidden="true" />Volver a pacientes</Button>
      <header>
        <h1 className="mt-1 text-2xl font-semibold">{patient.first_name} {patient.last_name}</h1>
        <p className="mt-1 text-muted-foreground">Datos del paciente, signos vitales e historial de consultas.</p>
      </header>
      {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
      <section className={cardClass}>
        <div className="mb-4 border-b border-border pb-3"><h2 className="text-base font-semibold">Datos del paciente</h2></div>
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div><dt className="text-sm text-muted-foreground">Documento</dt><dd className="font-medium">{patient.identity_type}: {patient.identity_number}</dd></div>
          <div><dt className="text-sm text-muted-foreground">Fecha de nacimiento</dt><dd className="font-medium">{patient.birth_date}</dd></div>
          <div><dt className="text-sm text-muted-foreground">Sexo</dt><dd className="font-medium">{patient.sex}</dd></div>
          <div><dt className="text-sm text-muted-foreground">Teléfono</dt><dd className="font-medium">{patient.phone || 'No registrado'}</dd></div>
          <div><dt className="text-sm text-muted-foreground">Origen</dt><dd className="font-medium">{patient.origin}</dd></div>
          <div><dt className="text-sm text-muted-foreground">Lengua materna</dt><dd className="font-medium">{patient.maternal_language}</dd></div>
          <div className="sm:col-span-2"><dt className="text-sm text-muted-foreground">Antecedentes</dt><dd className="font-medium">{patient.background || 'No registrados'}</dd></div>
        </dl>
      </section>
      <div className="grid gap-6 xl:grid-cols-2">
        <section className={cardClass}>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3"><div><h2 className="text-base font-semibold">Signos vitales</h2><p className="mt-1 text-sm text-muted-foreground">Mediciones ordenadas de la más reciente a la más antigua.</p></div></div>
          {!canReadVitals ? <p className="text-muted-foreground">No tenés permiso para consultar los signos vitales.</p> : vitals.length ? <ul className="divide-y divide-border">{vitals.map((vital) => <li className="flex flex-wrap items-center justify-between gap-3 py-3" key={vital.id}><div><strong>{new Date(vital.recorded_at).toLocaleString()}</strong><p className="text-sm text-muted-foreground">Temperatura {vital.temperature_c} °C · Pulso {vital.heart_rate_bpm} lpm · Presión {vital.systolic_bp}/{vital.diastolic_bp} · SpO₂ {vital.oxygen_saturation}%</p></div><Button variant="outline" size="sm" type="button" onClick={() => setSelectedVital(vital)}><Eye className="size-4" aria-hidden="true" />Ver registro</Button></li>)}</ul> : <p className="text-muted-foreground">No hay signos vitales registrados.</p>}
        </section>
        <section className={cardClass}>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3"><div><h2 className="text-base font-semibold">Historial de consultas</h2><p className="mt-1 text-sm text-muted-foreground">Diagnósticos, recetas y evolución clínica.</p></div>{canWriteConsultations && appointments.some((appointment) => appointment.status === 'ready_for_consultation' && appointment.consultation_id === null) && <Button className="h-9 gap-2 px-3" type="button" onClick={openConsultationDialog}><Plus className="size-4" aria-hidden="true" />Crear consulta</Button>}</div>
          {!canReadConsultations ? <p className="text-muted-foreground">No tenés permiso para consultar el historial.</p> : consultations.length ? <ul className="space-y-3">{consultations.map((consultation) => <li className="rounded-lg border p-4" key={consultation.id}><p className="text-sm text-muted-foreground">{new Date(consultation.created_at).toLocaleString()}</p><p><strong>Diagnóstico:</strong> {consultation.diagnosis}</p><p><strong>Receta:</strong> {consultation.prescription || 'Sin receta'}</p><p><strong>Evolución:</strong> {consultation.evolution || 'Sin indicaciones adicionales'}</p></li>)}</ul> : <p className="text-muted-foreground">No hay consultas registradas.</p>}
        </section>
      </div>
      <Dialog open={selectedVital !== null} onOpenChange={(open) => { if (!open) setSelectedVital(null) }}>
        <DialogContent className="sm:max-w-xl">
          <DialogHeader><DialogTitle>Detalle de signos vitales</DialogTitle><DialogDescription>{selectedVital && new Date(selectedVital.recorded_at).toLocaleString()}</DialogDescription></DialogHeader>
          {selectedVital && <dl className="grid gap-4 sm:grid-cols-2"><div><dt className="text-sm text-muted-foreground">Temperatura</dt><dd>{selectedVital.temperature_c} °C</dd></div><div><dt className="text-sm text-muted-foreground">Frecuencia cardíaca</dt><dd>{selectedVital.heart_rate_bpm} lpm</dd></div><div><dt className="text-sm text-muted-foreground">Frecuencia respiratoria</dt><dd>{selectedVital.respiratory_rate} /min</dd></div><div><dt className="text-sm text-muted-foreground">Presión arterial</dt><dd>{selectedVital.systolic_bp}/{selectedVital.diastolic_bp}</dd></div><div><dt className="text-sm text-muted-foreground">Saturación de oxígeno</dt><dd>{selectedVital.oxygen_saturation}%</dd></div><div className="sm:col-span-2"><dt className="text-sm text-muted-foreground">Notas</dt><dd>{selectedVital.notes || 'Sin notas'}</dd></div></dl>}
        </DialogContent>
      </Dialog>
      {canWriteConsultations && <Dialog open={consultationDialogOpen} onOpenChange={setConsultationDialogOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader><DialogTitle>Crear consulta</DialogTitle><DialogDescription>La consulta quedará asociada a {patient.first_name} {patient.last_name}.</DialogDescription></DialogHeader>
          {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
          {appointmentId && <TranslatorButton patientId={patientId} appointmentId={Number(appointmentId)} workflow="consultation" formActive={consultationDialogOpen} />}<form className="space-y-4" onSubmit={createConsultation}><label className="block">Turno<Select value={appointmentId} onValueChange={(value) => setAppointmentId(value ?? '')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná un turno" /></SelectTrigger><SelectContent>{appointments.filter((appointment) => appointment.status === 'ready_for_consultation' && appointment.consultation_id === null).map((appointment) => <SelectItem key={appointment.id} value={String(appointment.id)}>{new Date(appointment.starts_at).toLocaleString()} · {appointment.reason}</SelectItem>)}</SelectContent></Select></label>{appointmentId && <p className="text-sm text-muted-foreground">Profesional asignado: {appointments.find((appointment) => appointment.id === Number(appointmentId))?.physician_name}</p>}<label className="block">Diagnóstico<Textarea className="mt-1 min-h-24" required maxLength={4000} value={diagnosis} onChange={(event) => setDiagnosis(event.target.value)} /></label><label className="block">Receta<Textarea className="mt-1 min-h-20" maxLength={4000} value={prescription} onChange={(event) => setPrescription(event.target.value)} /></label><label className="block">Evolución e indicaciones<Textarea className="mt-1 min-h-20" maxLength={4000} value={evolution} onChange={(event) => setEvolution(event.target.value)} /></label><div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => setConsultationDialogOpen(false)}>Cancelar</Button><Button type="submit" disabled={!appointmentId}>Guardar consulta</Button></div></form>
        </DialogContent>
      </Dialog>}
    </main>
  )
}
