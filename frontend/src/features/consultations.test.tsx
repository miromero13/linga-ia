import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { ConsultationsPage } from './consultations/pages'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
afterEach(() => { cleanup(); vi.resetAllMocks(); useAuthStore.getState().clearSession() })
const user = (permissions: string[]) => useAuthStore.setState({ status: 'authenticated', user: { id: 1, email: 'doctor@example.test', display_name: 'Doctor', status: 'active', roles: [], permissions } })

describe('consultation history', () => {
  it('loads and renders patient history and submits diagnosis, prescription, and evolution', async () => {
    user(['consultations:read', 'consultations:write'])
    vi.mocked(apiRequest).mockImplementation(async (path, init) => {
      if (path === '/patients') return { items: [{ id: 2, first_name: 'Ana', last_name: 'Patient' }] } as never
      if (path === '/staff') return { items: [{ id: 3, display_name: 'Dr One' }] } as never
      if (path === '/consultations/patients/2/consultations') return [{ id: 4, patient_id: 2, staff_id: 3, diagnosis: 'Dolor', prescription: 'Medicina', evolution: 'Reposo', created_at: '2025-01-01T12:00:00Z' }] as never
      if (path === '/consultations' && init?.method === 'POST') return { id: 5, patient_id: 2, staff_id: 3, diagnosis: 'Nuevo', prescription: 'Rx', evolution: 'Control', created_at: '2025-01-02T12:00:00Z' } as never
      return [] as never
    })
    render(<ConsultationsPage />)
    expect(await screen.findByText('Diagnóstico:')).toBeInTheDocument()
    expect(screen.getByText('Dolor')).toBeInTheDocument(); expect(screen.getByText('Medicina')).toBeInTheDocument(); expect(screen.getByText('Reposo')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Diagnóstico'), { target: { value: 'Nuevo' } }); fireEvent.change(screen.getByLabelText('Receta'), { target: { value: 'Rx' } }); fireEvent.change(screen.getByLabelText('Evolución e indicaciones'), { target: { value: 'Control' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar consulta' }))
    expect(await screen.findByText('Nuevo')).toBeInTheDocument()
    expect(apiRequest).toHaveBeenCalledWith('/consultations', { method: 'POST', body: JSON.stringify({ patient_id: 2, staff_id: 3, diagnosis: 'Nuevo', prescription: 'Rx', evolution: 'Control' }) })
  })
  it('shows permission denial without making requests', () => { user(['patients:read']); render(<ConsultationsPage />); expect(screen.getByText('Acceso denegado')).toBeInTheDocument(); expect(apiRequest).not.toHaveBeenCalled() })
  it('shows API load errors', async () => { user(['consultations:read']); vi.mocked(apiRequest).mockRejectedValue(new Error('Forbidden')); render(<ConsultationsPage />); expect(await screen.findByRole('alert')).toHaveTextContent('Forbidden') })
})
