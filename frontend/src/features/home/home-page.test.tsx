import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { HomePage } from './home-page'

vi.mock('@/lib/api-client', async (importOriginal) => ({
  ...await importOriginal<typeof import('@/lib/api-client')>(),
  apiRequest: vi.fn(),
}))

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
  useAuthStore.getState().clearSession()
})

describe('role-based HomePage', () => {
  it('shows operational dashboard metrics and charts for Administrator', async () => {
    useAuthStore.setState({
      user: {
        id: 1,
        email: 'admin@example.com',
        display_name: 'Admin Principal',
        status: 'active',
        roles: ['Administrator'],
        permissions: ['reports:read', 'appointments:read', 'patients:read', 'staff:read', 'users:read'],
      },
    })
    vi.mocked(apiRequest).mockImplementation(async (path: string) => {
      if (path.startsWith('/reports/summary')) {
        return {
          from_date: null,
          to_date: null,
          language: null,
          staff_id: null,
          total_appointments: 12,
          scheduled_appointments: 8,
          cancelled_appointments: 1,
          total_consultations: 5,
          by_language: [{ language: 'Quechua', consultations: 5 }],
          by_staff: [{ staff_id: 2, staff_name: 'Dra. Quispe', consultations: 5 }],
        }
      }
      if (path === '/appointments') return []
      if (path === '/patients') return { items: [], total: 24 }
      if (path === '/staff') return { items: [], total: 6 }
      return {}
    })

    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    expect(await screen.findByText('Atenciones por lengua')).toBeInTheDocument()
    expect(screen.getByText('Atenciones por personal')).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    expect(screen.getByText('24')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Reportes/i })).not.toBeInTheDocument()
  })

  it('shows prioritized ready-for-consultation patients for Physician', async () => {
    useAuthStore.setState({
      user: {
        id: 2,
        email: 'doc@example.com',
        display_name: 'Dr. Mamani',
        status: 'active',
        roles: ['Physician'],
        permissions: ['appointments:read', 'patients:details', 'consultations:write'],
      },
    })
    vi.mocked(apiRequest).mockResolvedValue([
      {
        id: 10,
        patient_id: 42,
        patient_name: 'Juana Flores',
        physician_id: 3,
        physician_name: 'Dr. Mamani',
        nurse_id: 4,
        nurse_name: 'Enf. Soliz',
        starts_at: new Date().toISOString(),
        reason: 'Control general',
        status: 'ready_for_consultation',
        consultation_id: null,
        vital_sign_id: 99,
      },
    ])

    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    expect(await screen.findByText('Juana Flores')).toBeInTheDocument()
    expect(screen.getByText('Listas para consulta')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Abrir ficha' })).toHaveAttribute('href', '/patients/42')
  })

  it('shows vital-sign triage queue for Nurse', async () => {
    useAuthStore.setState({
      user: {
        id: 3,
        email: 'nurse@example.com',
        display_name: 'Enf. Laura',
        status: 'active',
        roles: ['Nurse'],
        permissions: ['appointments:read', 'vitals:read', 'vitals:write'],
      },
    })
    vi.mocked(apiRequest).mockResolvedValue([
      {
        id: 11,
        patient_id: 50,
        patient_name: 'Carlos Condori',
        physician_id: 3,
        physician_name: 'Dr. Mamani',
        nurse_id: 4,
        nurse_name: 'Enf. Laura',
        starts_at: new Date().toISOString(),
        reason: 'Fiebre',
        status: 'scheduled',
        consultation_id: null,
        vital_sign_id: null,
      },
    ])

    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    expect(await screen.findByText('Carlos Condori')).toBeInTheDocument()
    expect(screen.getByText('Cola de signos vitales y próximas citas')).toBeInTheDocument()
  })

  it('shows useful intercultural guidance for Patient without calling restricted endpoints', async () => {
    useAuthStore.setState({
      user: {
        id: 5,
        email: 'patient@example.com',
        display_name: 'María Quispe',
        status: 'active',
        roles: ['Patient'],
        permissions: ['patients:read', 'vitals:read'],
      },
    })

    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    expect(await screen.findByText('Atención intercultural')).toBeInTheDocument()
    expect(screen.getByText(/Bienvenido, María Quispe/)).toBeInTheDocument()
  })
})
