import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { format, isSameDay } from 'date-fns'
import { es } from 'date-fns/locale'
import {
  Activity,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Database,
  Download,
  Languages,
  Stethoscope,
  UserRound,
  Users,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from 'recharts'
import { apiRequest } from '@/lib/api-client'
import { downloadPdfReport } from '@/lib/pdf-report'
import { useAuthStore } from '@/stores/auth-store'
import { getReportSummary, type ReportSummary } from '@/features/reports/api'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ChartContainer, ChartTooltip, ChartTooltipContent } from '@/components/ui/chart'

type AppointmentItem = {
  id: number
  patient_id: number
  patient_name: string
  physician_id: number
  physician_name: string
  nurse_id: number | null
  nurse_name: string | null
  starts_at: string
  reason: string
  status: string
  consultation_id: number | null
  vital_sign_id: number | null
}

type CountResponse = { items?: unknown[]; total?: number }

const card = 'rounded-xl border border-border bg-card p-6 shadow-sm'

const roleLabels: Record<string, string> = {
  Administrator: 'Administrador',
  Physician: 'Médico',
  Nurse: 'Enfermería',
  'Administrative staff': 'Personal administrativo',
  Patient: 'Paciente',
}

const statusMeta: Record<string, { label: string; variant: 'default' | 'secondary' | 'outline' | 'destructive' }> = {
  scheduled: { label: 'Pendiente de signos vitales', variant: 'outline' },
  ready_for_consultation: { label: 'Lista para consulta', variant: 'default' },
  completed: { label: 'Consulta finalizada', variant: 'secondary' },
  cancelled: { label: 'Cancelada', variant: 'destructive' },
}

function getEffectiveStatus(appointment: AppointmentItem): string {
  if (appointment.status === 'cancelled') return 'cancelled'
  if (appointment.consultation_id != null || appointment.status === 'completed') return 'completed'
  return appointment.status
}

function KpiCard({
  label,
  value,
  hint,
  highlight = false,
}: {
  label: string
  value: number | string
  hint?: string
  highlight?: boolean
}) {
  return (
    <div
      className={`rounded-xl border bg-card p-5 shadow-sm ${
        highlight ? 'border-primary/50 bg-primary/[0.03]' : 'border-border'
      }`}
    >
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="mt-2 text-3xl font-semibold tabular-nums tracking-tight">{value}</p>
      {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
    </div>
  )
}

function QuickAction({
  to,
  title,
  description,
  icon: Icon,
}: {
  to: string
  title: string
  description: string
  icon: typeof CalendarDays
}) {
  return (
    <Link
      to={to}
      className="group flex items-start justify-between gap-3 rounded-xl border border-border bg-card p-4 shadow-sm transition-colors hover:border-primary/40 hover:bg-muted/30"
    >
      <div className="flex items-start gap-3">
        <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon className="size-4" aria-hidden="true" />
        </span>
        <div>
          <p className="text-sm font-semibold text-foreground">{title}</p>
          <p className="mt-0.5 text-xs text-muted-foreground">{description}</p>
        </div>
      </div>
      <ArrowRight
        className="mt-1 size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-foreground"
        aria-hidden="true"
      />
    </Link>
  )
}

export function HomePage() {
  const user = useAuthStore((state) => state.user)
  const roles = user?.roles ?? []
  const permissions = user?.permissions ?? []

  const isAdmin = roles.includes('Administrator') || permissions.includes('reports:read')
  const isPhysician = roles.includes('Physician')
  const isNurse = roles.includes('Nurse')
  const isAdminStaff = roles.includes('Administrative staff')
  const canReadAppointments = permissions.includes('appointments:read')
  const canReadPatients = permissions.includes('patients:read') && (isAdmin || isAdminStaff)
  const canReadStaff = permissions.includes('staff:read') && (isAdmin || isAdminStaff)

  const [summary, setSummary] = useState<ReportSummary | null>(null)
  const [appointments, setAppointments] = useState<AppointmentItem[]>([])
  const [patientsTotal, setPatientsTotal] = useState<number | null>(null)
  const [staffTotal, setStaffTotal] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    async function loadDashboard() {
      setLoading(true)
      const tasks: Promise<void>[] = []

      if (isAdmin) {
        tasks.push(
          getReportSummary({ fromDate: '', toDate: '', language: '', staffId: '' })
            .then((result) => {
              if (active) setSummary(result)
            })
            .catch(() => {
              if (active) setSummary(null)
            }),
        )
      }

      if (canReadAppointments) {
        tasks.push(
          apiRequest<AppointmentItem[]>('/appointments')
            .then((result) => {
              if (active) setAppointments(Array.isArray(result) ? result : [])
            })
            .catch(() => {
              if (active) setAppointments([])
            }),
        )
      }

      if (canReadPatients) {
        tasks.push(
          apiRequest<CountResponse>('/patients')
            .then((result) => {
              if (active) setPatientsTotal(typeof result.total === 'number' ? result.total : (result.items?.length ?? 0))
            })
            .catch(() => {
              if (active) setPatientsTotal(null)
            }),
        )
      }

      if (canReadStaff) {
        tasks.push(
          apiRequest<CountResponse>('/staff')
            .then((result) => {
              if (active) setStaffTotal(typeof result.total === 'number' ? result.total : (result.items?.length ?? 0))
            })
            .catch(() => {
              if (active) setStaffTotal(null)
            }),
        )
      }

      await Promise.all(tasks)
      if (active) setLoading(false)
    }

    void loadDashboard()
    return () => {
      active = false
    }
  }, [isAdmin, canReadAppointments, canReadPatients, canReadStaff])

  const today = useMemo(() => new Date(), [])
  const todayFormatted = useMemo(
    () => format(today, "EEEE, d 'de' MMMM 'de' yyyy", { locale: es }),
    [today],
  )

  const appointmentStats = useMemo(() => {
    let todayCount = 0
    let pendingVitals = 0
    let readyForConsultation = 0
    let completed = 0
    let cancelled = 0

    for (const appt of appointments) {
      const effective = getEffectiveStatus(appt)
      if (effective !== 'cancelled' && isSameDay(new Date(appt.starts_at), today)) {
        todayCount += 1
      }
      if (effective === 'scheduled') pendingVitals += 1
      else if (effective === 'ready_for_consultation') readyForConsultation += 1
      else if (effective === 'completed') completed += 1
      else if (effective === 'cancelled') cancelled += 1
    }

    return {
      total: appointments.length,
      todayCount,
      pendingVitals,
      readyForConsultation,
      completed,
      cancelled,
      active: pendingVitals + readyForConsultation,
    }
  }, [appointments, today])

  const prioritizedAppointments = useMemo(() => {
    const activeItems = appointments.filter((item) => {
      const status = getEffectiveStatus(item)
      return status !== 'cancelled' && status !== 'completed'
    })
    return activeItems
      .sort((a, b) => {
        if (isPhysician) {
          const aReady = a.status === 'ready_for_consultation' ? 0 : 1
          const bReady = b.status === 'ready_for_consultation' ? 0 : 1
          if (aReady !== bReady) return aReady - bReady
        }
        if (isNurse) {
          const aWait = a.status === 'scheduled' ? 0 : 1
          const bWait = b.status === 'scheduled' ? 0 : 1
          if (aWait !== bWait) return aWait - bWait
        }
        return new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()
      })
      .slice(0, 6)
  }, [appointments, isPhysician, isNurse])

  const introMessage = isAdmin
    ? 'Resumen operativo general de citas, atenciones por lengua y desempeño del equipo clínico.'
    : isPhysician
      ? 'Revisá las consultas listas para atender y tu agenda clínica del día.'
      : isNurse
        ? 'Controlá las citas pendientes de signos vitales y el flujo de triaje del día.'
        : isAdminStaff
          ? 'Seguí la agenda diaria, el registro de pacientes y la coordinación con el personal.'
          : 'Bienvenido a LingaIA. Consultá el estado general de tu espacio de atención intercultural.'

  const languageData = summary?.by_language ?? []
  const staffData = summary?.by_staff ?? []

  function exportOperationalReport() {
    if (!summary) return
    downloadPdfReport({
      filenamePrefix: 'reporte-operativo',
      title: 'Reporte Operativo General',
      subtitle: 'Resumen consolidado de citas, atenciones y actividad clínica',
      generatedBy: user?.display_name || user?.email,
      kpis: [
        { label: 'Citas totales', value: summary.total_appointments },
        { label: 'Atenciones', value: summary.total_consultations },
        { label: 'Pacientes', value: patientsTotal ?? '—' },
        { label: 'Personal clínico', value: staffTotal ?? '—' },
      ],
      sections: [
        {
          title: 'Atenciones por lengua materna',
          columns: [
            { header: 'Lengua materna', widthWeight: 3 },
            { header: 'Atenciones', widthWeight: 1, align: 'right' },
          ],
          rows: languageData.map((row) => [row.language, String(row.consultations)]),
          emptyMessage: 'Sin atenciones registradas por lengua.',
        },
        {
          title: 'Atenciones por personal clínico',
          columns: [
            { header: 'Profesional', widthWeight: 3 },
            { header: 'Atenciones', widthWeight: 1, align: 'right' },
          ],
          rows: staffData.map((row) => [row.staff_name, String(row.consultations)]),
          emptyMessage: 'Sin atenciones registradas por profesional.',
        },
      ],
    })
  }

  return (
    <main className="mx-2 w-auto space-y-6 px-6 py-10 text-foreground">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            LINGAIA · FUNDACIÓN · {todayFormatted}
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">
            {user?.display_name ? `Bienvenido, ${user.display_name}` : 'Inicio'}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">{introMessage}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isAdmin && summary && (
            <Button variant="outline" size="sm" type="button" onClick={exportOperationalReport}>
              <Download className="size-4" aria-hidden="true" />
              Descargar reporte
            </Button>
          )}
          {roles.map((role) => (
            <Badge key={role} variant="secondary">
              {roleLabels[role] ?? role}
            </Badge>
          ))}
        </div>
      </header>

      {loading ? (
        <p role="status" className="text-sm text-muted-foreground">
          Cargando resumen de actividad…
        </p>
      ) : (
        <>
          {/* Administrator Operational Dashboard */}
          {isAdmin && summary && (
            <>
              <section aria-label="Indicadores operativos" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <KpiCard
                  label="Citas totales"
                  value={summary.total_appointments}
                  hint={`${summary.scheduled_appointments} programadas · ${summary.cancelled_appointments} canceladas`}
                />
                <KpiCard
                  label="Atenciones registradas"
                  value={summary.total_consultations}
                  hint={`${languageData.length} lengua(s) atendida(s)`}
                  highlight
                />
                <KpiCard
                  label="Pacientes registrados"
                  value={patientsTotal ?? '—'}
                  hint="Base clínica activa"
                />
                <KpiCard
                  label="Personal clínico"
                  value={staffTotal ?? '—'}
                  hint="Profesionales registrados"
                />
              </section>

              <section aria-label="Gráficos de actividad" className={`${card} grid gap-8 xl:grid-cols-2`}>
                <div>
                  <div className="mb-3">
                    <h2 className="font-semibold">Atenciones por lengua</h2>
                    <p className="text-sm text-muted-foreground">Cantidad de consultas agrupadas por lengua materna.</p>
                  </div>
                  {languageData.length ? (
                    <ChartContainer
                      config={{ consultations: { label: 'Atenciones', color: 'var(--chart-1)' } }}
                      className="h-64 w-full aspect-auto"
                    >
                      <BarChart accessibilityLayer data={languageData} margin={{ left: 0, right: 8 }}>
                        <CartesianGrid vertical={false} />
                        <XAxis dataKey="language" tickLine={false} axisLine={false} tickMargin={8} />
                        <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                        <ChartTooltip cursor={false} content={<ChartTooltipContent />} />
                        <Bar dataKey="consultations" fill="var(--color-consultations)" radius={4} />
                      </BarChart>
                    </ChartContainer>
                  ) : (
                    <p className="py-10 text-sm text-muted-foreground">Sin atenciones registradas aún.</p>
                  )}
                </div>

                <div>
                  <div className="mb-3">
                    <h2 className="font-semibold">Atenciones por personal</h2>
                    <p className="text-sm text-muted-foreground">Cantidad de consultas registradas por profesional.</p>
                  </div>
                  {staffData.length ? (
                    <ChartContainer
                      config={{ consultations: { label: 'Atenciones', color: 'var(--chart-2)' } }}
                      className="h-64 w-full aspect-auto"
                    >
                      <BarChart accessibilityLayer data={staffData} layout="vertical" margin={{ left: 8, right: 12 }}>
                        <CartesianGrid horizontal={false} />
                        <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false} />
                        <YAxis dataKey="staff_name" type="category" width={100} tickLine={false} axisLine={false} tickMargin={8} />
                        <ChartTooltip cursor={false} content={<ChartTooltipContent />} />
                        <Bar dataKey="consultations" fill="var(--color-consultations)" radius={4} />
                      </BarChart>
                    </ChartContainer>
                  ) : (
                    <p className="py-10 text-sm text-muted-foreground">Sin atenciones registradas aún.</p>
                  )}
                </div>
              </section>
            </>
          )}

          {/* Physician KPIs */}
          {!isAdmin && isPhysician && (
            <section aria-label="Resumen médico" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                label="Listas para consulta"
                value={appointmentStats.readyForConsultation}
                hint="Con signos vitales registrados"
                highlight={appointmentStats.readyForConsultation > 0}
              />
              <KpiCard
                label="Citas de hoy"
                value={appointmentStats.todayCount}
                hint="Programadas para la jornada"
              />
              <KpiCard
                label="Pendientes de triaje"
                value={appointmentStats.pendingVitals}
                hint="Esperando signos vitales"
              />
              <KpiCard
                label="Consultas finalizadas"
                value={appointmentStats.completed}
                hint={`De ${appointmentStats.total} citas asignadas`}
              />
            </section>
          )}

          {/* Nurse KPIs */}
          {!isAdmin && isNurse && (
            <section aria-label="Resumen de enfermería" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                label="Pendientes de signos vitales"
                value={appointmentStats.pendingVitals}
                hint="Requieren registro de triaje"
                highlight={appointmentStats.pendingVitals > 0}
              />
              <KpiCard
                label="Listas para consulta"
                value={appointmentStats.readyForConsultation}
                hint="Derivadas al médico"
              />
              <KpiCard
                label="Citas de hoy"
                value={appointmentStats.todayCount}
                hint="Agenda activa del día"
              />
              <KpiCard
                label="Consultas finalizadas"
                value={appointmentStats.completed}
                hint="Atenciones completadas"
              />
            </section>
          )}

          {/* Administrative Staff KPIs */}
          {!isAdmin && isAdminStaff && (
            <section aria-label="Resumen administrativo" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                label="Citas de hoy"
                value={appointmentStats.todayCount}
                hint="Turnos activos para hoy"
                highlight={appointmentStats.todayCount > 0}
              />
              <KpiCard
                label="Citas pendientes"
                value={appointmentStats.active}
                hint={`${appointmentStats.pendingVitals} triaje · ${appointmentStats.readyForConsultation} consulta`}
              />
              <KpiCard
                label="Pacientes registrados"
                value={patientsTotal ?? '—'}
                hint="Historial disponible"
              />
              <KpiCard
                label="Personal clínico"
                value={staffTotal ?? '—'}
                hint="Médicos y enfermería"
              />
            </section>
          )}

          {/* Upcoming / Prioritized Appointments Queue (all roles with appointments:read) */}
          {canReadAppointments && (
            <section aria-label="Próximas citas" className={`${card} space-y-4`}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-semibold">
                    {isPhysician
                      ? 'Pacientes en espera y próximas consultas'
                      : isNurse
                        ? 'Cola de signos vitales y próximas citas'
                        : 'Próximas citas activas'}
                  </h2>
                  <p className="text-sm text-muted-foreground">
                    {isPhysician
                      ? 'Se priorizan los pacientes que ya cuentan con signos vitales.'
                      : isNurse
                        ? 'Se priorizan las citas que requieren registro de signos vitales.'
                        : 'Turnos programados y en curso ordenados por horario.'}
                  </p>
                </div>
                <Button variant="outline" size="sm" nativeButton={false} render={<Link to="/appointments" />}>
                  Ver agenda completa
                </Button>
              </div>

              {prioritizedAppointments.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-border text-muted-foreground">
                        <th className="py-2 pr-4 font-medium">Horario</th>
                        <th className="py-2 pr-4 font-medium">Paciente</th>
                        <th className="py-2 pr-4 font-medium">Profesional</th>
                        <th className="py-2 pr-4 font-medium">Motivo</th>
                        <th className="py-2 pr-4 font-medium">Estado</th>
                        <th className="py-2 text-right font-medium">Acción</th>
                      </tr>
                    </thead>
                    <tbody>
                      {prioritizedAppointments.map((item) => {
                        const effective = getEffectiveStatus(item)
                        const meta = statusMeta[effective] ?? { label: effective, variant: 'outline' as const }
                        return (
                          <tr key={item.id} className="border-b border-border last:border-0">
                            <td className="py-2.5 pr-4 whitespace-nowrap text-muted-foreground">
                              {format(new Date(item.starts_at), 'dd/MM HH:mm')}
                            </td>
                            <td className="py-2.5 pr-4 font-medium">{item.patient_name}</td>
                            <td className="py-2.5 pr-4 text-muted-foreground">{item.physician_name}</td>
                            <td className="py-2.5 pr-4 max-w-xs truncate text-muted-foreground">{item.reason}</td>
                            <td className="py-2.5 pr-4">
                              <Badge variant={meta.variant}>{meta.label}</Badge>
                            </td>
                            <td className="py-2.5 text-right">
                              {isPhysician && effective === 'ready_for_consultation' ? (
                                <Link
                                  to={`/patients/${item.patient_id}`}
                                  className="text-xs font-medium text-primary hover:underline"
                                >
                                  Abrir ficha
                                </Link>
                              ) : (
                                <Link
                                  to="/appointments"
                                  className="text-xs font-medium text-primary hover:underline"
                                >
                                  Gestionar
                                </Link>
                              )}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="rounded-lg border border-dashed border-border py-8 text-center text-sm text-muted-foreground">
                  No hay citas pendientes en este momento.
                </p>
              )}
            </section>
          )}

          {/* Patient / Fallback useful info */}
          {!isAdmin && !isPhysician && !isNurse && !isAdminStaff && (
            <section aria-label="Información de atención" className="grid gap-4 md:grid-cols-3">
              <div className={card}>
                <Activity className="size-5 text-primary" aria-hidden="true" />
                <h2 className="mt-3 font-semibold">Atención intercultural</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  LingaIA acompaña tus consultas con traducción asistida en lenguas originarias para una comunicación clara.
                </p>
              </div>
              <div className={card}>
                <CheckCircle2 className="size-5 text-primary" aria-hidden="true" />
                <h2 className="mt-3 font-semibold">Estado de tu cuenta</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Sesión activa como {user?.display_name ?? 'Usuario'}. Tus datos clínicos están protegidos por control de acceso.
                </p>
              </div>
              <div className={card}>
                <ClipboardList className="size-5 text-primary" aria-hidden="true" />
                <h2 className="mt-3 font-semibold">Próximos pasos</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Acudí a recepción para agendar o confirmar tu próxima consulta médica y actualización de signos vitales.
                </p>
              </div>
            </section>
          )}

          {/* Role-filtered Quick Actions */}
          <section aria-label="Accesos rápidos" className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">Accesos rápidos</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {canReadAppointments && (
                <QuickAction
                  to="/appointments"
                  title="Agenda de citas"
                  description={
                    isNurse
                      ? 'Registrar signos vitales y revisar turnos del día.'
                      : isPhysician
                        ? 'Atender consultas y revisar pacientes asignados.'
                        : 'Programar, reprogramar y coordinar citas.'
                  }
                  icon={isPhysician ? Stethoscope : CalendarDays}
                />
              )}
              {canReadPatients && (
                <QuickAction
                  to="/patients"
                  title="Pacientes"
                  description="Consultar y actualizar el registro de pacientes."
                  icon={UserRound}
                />
              )}
              {(isAdmin || isAdminStaff) && (
                <QuickAction
                  to="/translator"
                  title="Traductor"
                  description="Iniciar sesiones de traducción asistida en tiempo real."
                  icon={Languages}
                />
              )}
              {isAdmin && (
                <QuickAction
                  to="/datasets"
                  title="Datasets"
                  description="Administrar corpus lingüísticos y entrenamientos."
                  icon={Database}
                />
              )}
              {permissions.includes('users:read') && (
                <QuickAction
                  to="/admin/users"
                  title="Administrativo"
                  description="Gestionar cuentas de usuario y roles del sistema."
                  icon={Users}
                />
              )}
            </div>
          </section>
        </>
      )}
    </main>
  )
}
