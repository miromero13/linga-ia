import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { AppointmentsPage } from './appointments/pages'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
vi.mock('react-router-dom', () => ({ Link: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => <a {...props}>{children}</a> }))
afterEach(() => { cleanup(); vi.resetAllMocks(); useAuthStore.getState().clearSession() })
const user = (permissions: string[]) => useAuthStore.setState({ status: 'authenticated', user: { id: 1, email: 'staff@example.test', display_name: 'Staff', status: 'active', roles: [], permissions } })
const appointment = { id: 7, patient_id: 2, physician_id: 3, starts_at: '2025-02-01T12:00:00Z', reason: 'Control', status: 'scheduled' }

describe('internal appointment management', () => {
  it('schedules, reschedules and cancels appointments through the API', async () => {
    user(['appointments:read', 'appointments:write'])
    vi.mocked(apiRequest).mockImplementation(async (path, init) => {
      if (path === '/appointments' && init?.method === 'POST') return { ...appointment, id: 8 } as never
      if (path === '/appointments/7') return { ...appointment, starts_at: '2025-02-02T12:00:00Z' } as never
      if (path === '/appointments/7/cancel') return { ...appointment, status: 'cancelled' } as never
      if (path === '/appointments') return [appointment] as never
      if (path === '/patients') return { items: [{ id: 2, first_name: 'Ana', last_name: 'Patient' }] } as never
      if (path === '/staff') return { items: [{ id: 3, display_name: 'Dr One' }] } as never
      return [] as never
    })
    vi.spyOn(window, 'prompt').mockReturnValue('2025-02-02T12:00')
    render(<AppointmentsPage />)
    expect(await screen.findByText('Control · scheduled')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Fecha y hora'), { target: { value: '2025-02-03T12:00' } }); fireEvent.change(screen.getByLabelText('Motivo'), { target: { value: 'Control' } }); fireEvent.click(screen.getByRole('button', { name: 'Programar cita' }))
    expect(await screen.findByText('Control · scheduled')).toBeInTheDocument()
    expect(apiRequest).toHaveBeenCalledWith('/appointments', expect.objectContaining({ method: 'POST', body: expect.stringContaining('"patient_id":2') }))
    fireEvent.click(screen.getAllByRole('button', { name: 'Reprogramar' })[0]); expect(apiRequest).toHaveBeenCalledWith('/appointments/7', expect.objectContaining({ method: 'PATCH' }))
    fireEvent.click(screen.getAllByRole('button', { name: 'Cancelar cita' })[0]); expect(apiRequest).toHaveBeenCalledWith('/appointments/7/cancel', { method: 'POST' })
  })
  it('denies users without appointment permission', () => { user(['patients:read']); render(<AppointmentsPage />); expect(screen.getByText('Acceso denegado')).toBeInTheDocument(); expect(apiRequest).not.toHaveBeenCalled() })
  it('surfaces scheduling conflicts and API errors', async () => { user(['appointments:read', 'appointments:write']); vi.mocked(apiRequest).mockImplementation(async (path, init) => { if (path === '/appointments' && init?.method === 'POST') throw new Error('The physician already has an appointment at this time.'); if (path === '/appointments') return [] as never; if (path === '/patients') return { items: [{ id: 2, first_name: 'Ana', last_name: 'Patient' }] } as never; if (path === '/staff') return { items: [{ id: 3, display_name: 'Dr One' }] } as never; return [] as never }); render(<AppointmentsPage />); await screen.findByLabelText('Fecha y hora'); fireEvent.change(screen.getByLabelText('Fecha y hora'), { target: { value: '2025-02-03T12:00' } }); fireEvent.change(screen.getByLabelText('Motivo'), { target: { value: 'Control' } }); fireEvent.click(screen.getByRole('button', { name: 'Programar cita' })); expect(await screen.findByRole('alert')).toHaveTextContent('The physician already has an appointment at this time.') })
})
