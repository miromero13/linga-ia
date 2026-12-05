import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Download, Plus } from 'lucide-react'
import { addDays, addWeeks, endOfWeek, format, isSameDay, startOfDay, startOfWeek } from 'date-fns'
import { es } from 'date-fns/locale'
import { Button } from '@/components/ui/button'
import { Calendar as ScheduleCalendar } from '@/components/ui/calendar'
import { DateTimePickerField } from '@/components/ui/date-picker-field'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { apiRequest } from '@/lib/api-client'
import { downloadPdfReport } from '@/lib/pdf-report'
import { useAuthStore } from '@/stores/auth-store'
import { VitalSignDialog } from '@/features/vitals/vital-sign-dialog'
import { TranslatorButton } from '@/features/translator/translator-button'

type Appointment = { id: number; patient_id: number; patient_name: string; physician_id: number; physician_name: string; nurse_id: number | null; nurse_name: string | null; starts_at: string; reason: string; status: string; reschedule_reason: string | null; consultation_id: number | null; vital_sign_id: number | null }
type Patient = { id: number; first_name: string; last_name: string }
type Staff = { id: number; full_name: string; position: string }
type Consultation = { id: number; appointment_id: number | null; patient_id: number; staff_id: number; diagnosis: string; prescription: string | null; evolution: string | null; created_at: string }
type ViewMode = 'day' | 'week'

const defaultStartsAt = () => new Date().toISOString().slice(0, 16)
const weekOptions = { weekStartsOn: 1 as const }
const statusLabels: Record<string, string> = { scheduled: 'Pendiente de signos vitales', ready_for_consultation: 'Lista para consulta', completed: 'Consulta finalizada', cancelled: 'Cancelada' }

function appointmentDate(appointment: Appointment) {
  return new Date(appointment.starts_at)
}

export function AppointmentsPage() {
  const user = useAuthStore((state) => state.user)
  const permissions = user?.permissions ?? []
  const roles = user?.roles ?? []
  const canRead = permissions.includes('appointments:read')
  const canManage = permissions.includes('appointments:write')
  const isPhysician = roles.includes('Physician')
  const isNurse = roles.includes('Nurse')
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [patients, setPatients] = useState<Patient[]>([])
  const [staff, setStaff] = useState<Staff[]>([])
  const [selectedDate, setSelectedDate] = useState<Date | null>(null)
  const [viewMode, setViewMode] = useState<ViewMode>('day')
  const [patientId, setPatientId] = useState('')
  const [physicianId, setPhysicianId] = useState('')
  const [nurseId, setNurseId] = useState('')
  const [startsAt, setStartsAt] = useState(defaultStartsAt)
  const [reason, setReason] = useState('')
  const [rescheduleReason, setRescheduleReason] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingAppointment, setEditingAppointment] = useState<Appointment | null>(null)
  const [consultationAppointment, setConsultationAppointment] = useState<Appointment | null>(null)
  const [vitalAppointment, setVitalAppointment] = useState<Appointment | null>(null)
  const [cancellationAppointment, setCancellationAppointment] = useState<Appointment | null>(null)
  const [diagnosis, setDiagnosis] = useState('')
  const [prescription, setPrescription] = useState('')
  const [evolution, setEvolution] = useState('')
  const [error, setError] = useState<string | null>(null)

  const activeDate = selectedDate ?? startOfDay(new Date())
  const weekStart = startOfWeek(activeDate, weekOptions)
  const weekEnd = endOfWeek(activeDate, weekOptions)
  const title = canManage ? 'Citas' : 'Agenda'
  const description = canManage ? 'Programación y seguimiento para usuarios internos autorizados.' : 'Turnos asignados para tu trabajo clínico.'

  async function load() {
    try {
      const items = await apiRequest<Appointment[]>('/appointments')
      setAppointments(items)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudieron cargar las citas.')
    }
  }

  useEffect(() => {
    if (!canRead) return
    void load()
    if (!canManage) return
    void Promise.all([apiRequest<{ items: Patient[] }>('/patients'), apiRequest<{ items: Staff[] }>('/staff')])
      .then(([patientsResponse, staffResponse]) => {
        setPatients(patientsResponse.items)
        setStaff(staffResponse.items)
        if (patientsResponse.items[0]) setPatientId(String(patientsResponse.items[0].id))
        if (staffResponse.items[0]) setPhysicianId(String(staffResponse.items[0].id))
        const firstNurse = staffResponse.items.find((member) => /enfermer|nurse/i.test(member.position))
        if (firstNurse) setNurseId(String(firstNurse.id))
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'No se pudieron cargar los datos.'))
  }, [canRead, canManage])

  const visibleAppointments = useMemo(() => appointments
    .filter((appointment) => viewMode === 'day'
      ? isSameDay(appointmentDate(appointment), activeDate)
      : appointmentDate(appointment) >= weekStart && appointmentDate(appointment) <= weekEnd)
    .sort((a, b) => a.starts_at.localeCompare(b.starts_at)), [activeDate, appointments, viewMode, weekEnd, weekStart])

  function selectDate(date: Date) {
    setSelectedDate(startOfDay(date))
  }

  function movePeriod(direction: number) {
    selectDate(viewMode === 'day' ? addDays(activeDate, direction) : addWeeks(activeDate, direction))
  }

  function openCreateDialog() {
    setEditingAppointment(null)
    setStartsAt(defaultStartsAt())
    setReason('')
    setError(null)
    setDialogOpen(true)
  }

  function openRescheduleDialog(appointment: Appointment) {
    setEditingAppointment(appointment)
    setStartsAt(new Date(appointment.starts_at).toISOString().slice(0, 16))
    setRescheduleReason('')
    setError(null)
    setDialogOpen(true)
  }

  function closeDialog(open: boolean) {
    setDialogOpen(open)
    if (!open) setEditingAppointment(null)
  }

  function openConsultationDialog(appointment: Appointment) {
    setConsultationAppointment(appointment)
    setDiagnosis('')
    setPrescription('')
    setEvolution('')
    setError(null)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    try {
      if (editingAppointment) {
        const updated = await apiRequest<Appointment>(`/appointments/${editingAppointment.id}`, { method: 'PATCH', body: JSON.stringify({ starts_at: new Date(startsAt).toISOString(), reason: rescheduleReason }) })
        setAppointments((items) => items.map((item) => item.id === updated.id ? updated : item).sort((a, b) => a.starts_at.localeCompare(b.starts_at)))
      } else {
        const appointment = await apiRequest<Appointment>('/appointments', { method: 'POST', body: JSON.stringify({ patient_id: Number(patientId), physician_id: Number(physicianId), nurse_id: nurseId ? Number(nurseId) : null, starts_at: new Date(startsAt).toISOString(), reason }) })
        setAppointments((items) => [...items, appointment].sort((a, b) => a.starts_at.localeCompare(b.starts_at)))
        selectDate(appointmentDate(appointment))
      }
      closeDialog(false)
    } catch (e) {
      setError(e instanceof Error ? e.message : editingAppointment ? 'No se pudo reprogramar la cita.' : 'No se pudo programar la cita.')
    }
  }

  async function createConsultation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!consultationAppointment) return
    setError(null)
    try {
      const consultation = await apiRequest<Consultation>('/consultations', { method: 'POST', body: JSON.stringify({ appointment_id: consultationAppointment.id, patient_id: consultationAppointment.patient_id, staff_id: consultationAppointment.physician_id, diagnosis, prescription: prescription || null, evolution: evolution || null }) })
      setAppointments((items) => items.map((item) => item.id === consultationAppointment.id ? { ...item, consultation_id: consultation.id, status: 'completed' } : item))
      setConsultationAppointment(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo guardar la consulta.')
    }
  }

  async function cancel(appointment: Appointment) {
    setError(null)
    try {
      const updated = await apiRequest<Appointment>(`/appointments/${appointment.id}/cancel`, { method: 'POST' })
      setAppointments((items) => items.map((item) => item.id === appointment.id ? updated : item))
      setCancellationAppointment(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo cancelar la cita.')
    }
  }

  function renderAppointment(appointment: Appointment) {
    const patient = patients.find((item) => item.id === appointment.patient_id)
    const clinician = staff.find((item) => item.id === appointment.physician_id)
    return <article key={appointment.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-4"><div><p className="font-medium">{patient ? `${patient.first_name} ${patient.last_name}` : appointment.patient_name}</p><p className="text-sm text-muted-foreground">{format(appointmentDate(appointment), "EEEE d 'de' MMMM · HH:mm", { locale: es })} · {clinician?.full_name || appointment.physician_name}</p><p className="text-sm">{appointment.reason} · {statusLabels[appointment.status] || appointment.status}</p>{appointment.reschedule_reason && <p className="text-sm text-muted-foreground">Motivo de reprogramación: {appointment.reschedule_reason}</p>}</div><div className="flex flex-wrap items-center gap-2">{isPhysician && appointment.status === 'ready_for_consultation' && appointment.consultation_id === null && <><Button variant="outline" size="sm" render={<Link to={`/patients/${appointment.patient_id}`} />}>Ver datos</Button><Button variant="outline" size="sm" type="button" onClick={() => openConsultationDialog(appointment)}>Agregar consulta</Button></>}{isNurse && appointment.status === 'scheduled' && appointment.vital_sign_id === null && <><Button variant="outline" size="sm" type="button" onClick={() => setVitalAppointment(appointment)}>Agregar signos vitales</Button></>}{canManage && appointment.status === 'scheduled' && <><Button variant="outline" size="sm" type="button" onClick={() => openRescheduleDialog(appointment)}>Reprogramar</Button><Button variant="destructive" size="sm" type="button" onClick={() => setCancellationAppointment(appointment)}>Cancelar cita</Button></>}</div></article>
  }

  function exportReport() {
    downloadPdfReport({
      filenamePrefix: 'reporte-citas',
      title: 'Reporte de Citas',
      subtitle: 'Agenda de turnos y estado de atención clínica',
      generatedBy: user?.display_name || user?.email,
      filterSummary: `Total de citas en agenda: ${appointments.length}`,
      kpis: [
        { label: 'Citas totales', value: appointments.length },
        { label: 'Pend. signos vitales', value: appointments.filter((item) => item.status === 'scheduled').length },
        { label: 'Listas p/ consulta', value: appointments.filter((item) => item.status === 'ready_for_consultation').length },
        { label: 'Finalizadas', value: appointments.filter((item) => item.status === 'completed' || item.consultation_id !== null).length },
      ],
      sections: [
        {
          title: 'Detalle de citas programadas',
          columns: [
            { header: 'Fecha y hora', widthWeight: 1.3 },
            { header: 'Paciente', widthWeight: 1.6 },
            { header: 'Médico', widthWeight: 1.5 },
            { header: 'Motivo', widthWeight: 1.8 },
            { header: 'Estado', widthWeight: 1.4 },
          ],
          rows: appointments.map((item) => [
            format(appointmentDate(item), 'dd/MM/yyyy HH:mm'),
            item.patient_name,
            item.physician_name,
            item.reason,
            statusLabels[item.status] || item.status,
          ]),
          emptyMessage: 'No hay citas registradas.',
        },
      ],
    })
  }

  if (!canRead) return <main className="mx-2 w-auto space-y-6 px-6 py-10"><h1 className="text-xl font-semibold">Acceso denegado</h1><p>Tu cuenta no tiene permiso para consultar los turnos.</p></main>

  return <main className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
    <header className="flex flex-wrap items-end justify-between gap-4"><div><h1 className="text-2xl font-semibold">{title}</h1><p className="text-muted-foreground">{description}</p></div><div className="flex flex-wrap gap-2"><Button variant="outline" className="h-9 gap-2 px-3" type="button" onClick={exportReport}><Download className="size-4" aria-hidden="true" />Descargar reporte</Button>{canManage && <Button className="h-9 gap-2 px-3" type="button" onClick={openCreateDialog}><Plus className="size-4" aria-hidden="true" />Programar cita</Button>}</div></header>
    {error && <p role="alert" className="text-destructive">{error}</p>}
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-card p-3 shadow-sm"><div className="flex min-w-0 items-center gap-2"><Button variant="ghost" size="icon" type="button" onClick={() => movePeriod(-1)} aria-label={viewMode === 'day' ? 'Día anterior' : 'Semana anterior'}><ChevronLeft className="size-4" /></Button><Popover><PopoverTrigger render={<Button variant="ghost" className="h-auto min-w-0 justify-start px-2 py-1 text-left" />}>{viewMode === 'day' ? <span className="text-base font-semibold capitalize">{format(activeDate, "EEEE d 'de' MMMM", { locale: es })}</span> : <span className="text-base font-semibold">{`Semana del ${format(weekStart, 'd MMM', { locale: es })} al ${format(weekEnd, 'd MMM', { locale: es })}`}</span>}</PopoverTrigger><PopoverContent className="w-auto p-0" align="start"><ScheduleCalendar mode="single" selected={activeDate} defaultMonth={activeDate} onSelect={(date) => date && selectDate(date)} locale={es} weekStartsOn={1} /></PopoverContent></Popover><Button variant="ghost" size="icon" type="button" onClick={() => movePeriod(1)} aria-label={viewMode === 'day' ? 'Día siguiente' : 'Semana siguiente'}><ChevronRight className="size-4" /></Button><Button variant="outline" size="sm" type="button" onClick={() => selectDate(new Date())}>Hoy</Button></div><div className="flex rounded-lg border p-1"><Button variant={viewMode === 'day' ? 'secondary' : 'ghost'} size="sm" type="button" onClick={() => setViewMode('day')}>Día</Button><Button variant={viewMode === 'week' ? 'secondary' : 'ghost'} size="sm" type="button" onClick={() => setViewMode('week')}>Semana</Button></div></div>
      <div className="min-w-0">{viewMode === 'day' ? <div className="space-y-3">{visibleAppointments.map(renderAppointment)}{visibleAppointments.length === 0 && <p className="rounded-lg border border-dashed p-6 text-muted-foreground">No hay turnos para este día.</p>}</div> : <div className="space-y-4">{Array.from({ length: 7 }, (_, index) => { const date = addDays(weekStart, index); const items = visibleAppointments.filter((item) => isSameDay(appointmentDate(item), date)); return <section key={date.toISOString()} className="space-y-2"><h3 className="text-sm font-medium capitalize">{format(date, "EEEE d 'de' MMMM", { locale: es })}</h3>{items.length ? items.map(renderAppointment) : <p className="rounded-lg border border-dashed p-3 text-sm text-muted-foreground">Sin turnos</p>}</section> })}</div>}</div>
    </section>
    {canManage && <Dialog open={cancellationAppointment !== null} onOpenChange={(open) => { if (!open) setCancellationAppointment(null) }}><DialogContent className="sm:max-w-md"><DialogHeader><DialogTitle>Confirmar cancelación</DialogTitle><DialogDescription>Esta acción cambiará el estado del turno y no se puede deshacer desde esta pantalla.</DialogDescription></DialogHeader>{cancellationAppointment && <div className="space-y-4"><div className="rounded-lg border bg-muted/40 p-3 text-sm"><p className="font-medium">{cancellationAppointment.patient_name}</p><p className="text-muted-foreground">{format(appointmentDate(cancellationAppointment), "EEEE d 'de' MMMM · HH:mm", { locale: es })}</p><p className="text-muted-foreground">Motivo: {cancellationAppointment.reason}</p></div><div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => setCancellationAppointment(null)}>Volver</Button><Button type="button" variant="destructive" onClick={() => void cancel(cancellationAppointment)}>Confirmar cancelación</Button></div></div>}</DialogContent></Dialog>}
    {canManage && <Dialog open={dialogOpen} onOpenChange={closeDialog}><DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl"><DialogHeader><DialogTitle>{editingAppointment ? 'Reprogramar cita' : 'Programar cita'}</DialogTitle><DialogDescription>{editingAppointment ? 'Actualizá la fecha, hora y motivo de la reprogramación.' : 'Completá los datos para agregar una cita a la agenda.'}</DialogDescription></DialogHeader>{error && <p role="alert" className="text-destructive">{error}</p>}<form className="space-y-4" onSubmit={submit}>{!editingAppointment && <><label className="block">Paciente<Select value={patientId} onValueChange={(value) => setPatientId(value ?? '')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná un paciente">{patients.find((patient) => String(patient.id) === patientId) && `${patients.find((patient) => String(patient.id) === patientId)?.first_name} ${patients.find((patient) => String(patient.id) === patientId)?.last_name}`}</SelectValue></SelectTrigger><SelectContent>{patients.map((patient) => <SelectItem key={patient.id} value={String(patient.id)}>{patient.first_name} {patient.last_name}</SelectItem>)}</SelectContent></Select></label><label className="block">Médico<Select value={physicianId} onValueChange={(value) => setPhysicianId(value ?? '')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná un médico">{staff.find((member) => String(member.id) === physicianId)?.full_name}</SelectValue></SelectTrigger><SelectContent>{staff.filter((member) => /médic|medic|physician|doctor/i.test(`${member.position} ${member.full_name}`)).map((member) => <SelectItem key={member.id} value={String(member.id)}>{member.full_name}</SelectItem>)}</SelectContent></Select></label><label className="block">Enfermería<Select value={nurseId} onValueChange={(value) => setNurseId(value ?? '')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue placeholder="Seleccioná enfermería">{staff.find((member) => String(member.id) === nurseId)?.full_name}</SelectValue></SelectTrigger><SelectContent>{staff.filter((member) => /enfermer|nurse/i.test(`${member.position} ${member.full_name}`)).map((member) => <SelectItem key={member.id} value={String(member.id)}>{member.full_name}</SelectItem>)}</SelectContent></Select></label></>}<label className="block">Fecha y hora<DateTimePickerField value={startsAt} onChange={setStartsAt} placeholder="Seleccioná fecha y hora" /></label>{editingAppointment ? <label className="block">Motivo de reprogramación<Input className="mt-1 !h-10" required maxLength={500} value={rescheduleReason} onChange={(event) => setRescheduleReason(event.target.value)} /></label> : <label className="block">Motivo<Input className="mt-1 !h-10" required maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} /></label>}<div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => closeDialog(false)}>Cancelar</Button><Button type="submit" disabled={!patientId || !physicianId}>{editingAppointment ? 'Guardar cambios' : 'Programar cita'}</Button></div></form></DialogContent></Dialog>}
    {isPhysician && <Dialog open={consultationAppointment !== null} onOpenChange={(open) => { if (!open) setConsultationAppointment(null) }}><DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl"><DialogHeader><DialogTitle>Agregar consulta</DialogTitle><DialogDescription>La consulta quedará asociada al turno actual.</DialogDescription></DialogHeader>{consultationAppointment && <><TranslatorButton patientId={consultationAppointment.patient_id} appointmentId={consultationAppointment.id} workflow="consultation" formActive /><form className="space-y-4" onSubmit={createConsultation}><p className="text-sm text-muted-foreground">{consultationAppointment.patient_name} · {format(appointmentDate(consultationAppointment), "EEEE d 'de' MMMM · HH:mm", { locale: es })}</p><label className="block">Diagnóstico<Textarea className="mt-1 min-h-24" required maxLength={4000} value={diagnosis} onChange={(event) => setDiagnosis(event.target.value)} /></label><label className="block">Receta<Textarea className="mt-1 min-h-20" maxLength={4000} value={prescription} onChange={(event) => setPrescription(event.target.value)} /></label><label className="block">Evolución e indicaciones<Textarea className="mt-1 min-h-20" maxLength={4000} value={evolution} onChange={(event) => setEvolution(event.target.value)} /></label><div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => setConsultationAppointment(null)}>Cancelar</Button><Button type="submit">Guardar consulta</Button></div></form></>}</DialogContent></Dialog>}
    {isNurse && vitalAppointment && <VitalSignDialog open={vitalAppointment !== null} onOpenChange={(open) => { if (!open) setVitalAppointment(null) }} patientId={vitalAppointment.patient_id} patientName={vitalAppointment.patient_name} appointmentId={vitalAppointment.id} onSaved={() => setAppointments((items) => items.map((item) => item.id === vitalAppointment.id ? { ...item, vital_sign_id: -1, status: 'ready_for_consultation' } : item))} />}
  </main>
}
