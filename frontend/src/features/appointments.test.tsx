import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { AppointmentsPage } from './appointments/pages'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
vi.mock('react-router-dom', () => ({ Link: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => <a {...props}>{children}</a> }))
afterEach(() => { cleanup(); vi.useRealTimers(); vi.resetAllMocks(); useAuthStore.getState().clearSession() })
const user = (permissions: string[]) => useAuthStore.setState({ status: 'authenticated', user: { id: 1, email: 'staff@example.test', display_name: 'Staff', status: 'active', roles: [], permissions } })
const appointment = { id: 7, patient_id: 2, physician_id: 3, starts_at: '2025-02-01T12:00:00Z', reason: 'Control', status: 'scheduled' }

describe('internal appointment management', () => {
  it('schedules, reschedules and cancels appointments through the API', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2025-02-01T12:00:00'))
    user(['appointments:read', 'appointments:write'])
    vi.mocked(apiRequest).mockImplementation(async (path, init) => {
      if (path === '/appointments' && init?.method === 'POST') return { ...appointment, id: 8 } as never
      if (path === '/appointments/7') return { ...appointment, starts_at: '2025-02-01T13:00:00Z' } as never
      if (path === '/appointments/7/cancel') return { ...appointment, status: 'cancelled' } as never
      if (path === '/appointments') return [appointment] as never
      if (path === '/patients') return { items: [{ id: 2, first_name: 'Ana', last_name: 'Patient' }] } as never
      if (path === '/staff') return { items: [{ id: 3, display_name: 'Dr One' }] } as never
      return [] as never
    })
    render(<AppointmentsPage />)
    expect(await screen.findByText('Control · Pendiente de signos vitales')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Programar cita' }))
    const createDialog = screen.getByRole('dialog')
    fireEvent.change(within(createDialog).getByLabelText('Motivo'), { target: { value: 'Control' } })
    fireEvent.click(within(createDialog).getByRole('button', { name: 'Programar cita' }))
    expect(await screen.findByText('Control · Pendiente de signos vitales')).toBeInTheDocument()
    expect(apiRequest).toHaveBeenCalledWith('/appointments', expect.objectContaining({ method: 'POST', body: expect.stringContaining('"patient_id":2') }))
    fireEvent.click(screen.getAllByRole('button', { name: 'Reprogramar' })[0])
    const rescheduleDialog = screen.getByRole('dialog')
    fireEvent.change(within(rescheduleDialog).getByLabelText('Motivo de reprogramación'), { target: { value: 'Cambio solicitado' } })
    fireEvent.click(within(rescheduleDialog).getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/appointments/7', expect.objectContaining({ method: 'PATCH' })))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    fireEvent.click(screen.getAllByRole('button', { name: 'Cancelar cita' })[1])
    expect(screen.getByRole('dialog', { name: 'Confirmar cancelación' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar cancelación' }))
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/appointments/7/cancel', { method: 'POST' }))
  })
  it('defaults the agenda to the current day and week instead of the first appointment', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2025-02-10T12:00:00'))
    useAuthStore.setState({ status: 'authenticated', user: { id: 2, email: 'doctor@example.test', display_name: 'Doctor', status: 'active', roles: ['Physician'], permissions: ['appointments:read', 'patients:read', 'staff:read'] } })
    vi.mocked(apiRequest).mockImplementation(async (path) => {
      if (path === '/appointments') return [appointment] as never
      if (path === '/patients') return { items: [{ id: 2, first_name: 'Ana', last_name: 'Patient' }] } as never
      if (path === '/staff') return { items: [{ id: 3, full_name: 'Dr One' }] } as never
      return [] as never
    })
    render(<AppointmentsPage />)
    expect(await screen.findByRole('heading', { name: 'Agenda' })).toBeInTheDocument()
    expect(screen.getByText(/lunes 10 de febrero/i)).toBeInTheDocument()
    expect(screen.queryByText('Control · Pendiente de signos vitales')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /lunes 10 de febrero/i }))
    expect(screen.getByRole('grid', { name: 'febrero 2025' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Semana' }))
    expect(screen.getByText(/Semana del 10 feb al 16 feb/i)).toBeInTheDocument()
    expect(screen.queryByText('Control · Pendiente de signos vitales')).not.toBeInTheDocument()
  })
  it('denies users without appointment permission', () => { user(['patients:read']); render(<AppointmentsPage />); expect(screen.getByText('Acceso denegado')).toBeInTheDocument(); expect(apiRequest).not.toHaveBeenCalled() })
  it('surfaces scheduling conflicts and API errors', async () => { user(['appointments:read', 'appointments:write']); vi.mocked(apiRequest).mockImplementation(async (path, init) => { if (path === '/appointments' && init?.method === 'POST') throw new Error('The physician already has an appointment at this time.'); if (path === '/appointments') return [] as never; if (path === '/patients') return { items: [{ id: 2, first_name: 'Ana', last_name: 'Patient' }] } as never; if (path === '/staff') return { items: [{ id: 3, display_name: 'Dr One' }] } as never; return [] as never }); render(<AppointmentsPage />); await screen.findByRole('button', { name: 'Programar cita' }); fireEvent.click(screen.getByRole('button', { name: 'Programar cita' })); const dialog = screen.getByRole('dialog'); fireEvent.change(within(dialog).getByLabelText('Motivo'), { target: { value: 'Control' } }); fireEvent.click(within(dialog).getByRole('button', { name: 'Programar cita' })); expect(await within(dialog).findByRole('alert')).toHaveTextContent('The physician already has an appointment at this time.') })
})
