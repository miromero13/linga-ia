import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'
import { PatientDetailPage } from './detail-page'

const navigate = vi.fn()

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
vi.mock('react-router-dom', () => ({
  useNavigate: () => navigate,
  useParams: () => ({ patientId: '2' }),
}))
afterEach(() => { cleanup(); vi.resetAllMocks(); useAuthStore.getState().clearSession() })

const patient = { id: 2, identity_type: 'DNI', identity_number: 'A1', first_name: 'Ana', last_name: 'Patient', birth_date: '1990-01-01', sex: 'Femenino', phone: '+51 900', origin: 'Cusco', maternal_language: 'Quechua', background: 'Asma', status: 'active' }
const vital = { id: 8, patient_id: 2, recorded_at: '2025-02-01T12:00:00Z', temperature_c: 37, heart_rate_bpm: 80, respiratory_rate: 18, systolic_bp: 120, diastolic_bp: 80, oxygen_saturation: 98, notes: 'Control' }
const consultation = { id: 4, patient_id: 2, staff_id: 3, appointment_id: null, diagnosis: 'Dolor', prescription: 'Medicina', evolution: 'Reposo', created_at: '2025-01-01T12:00:00Z' }
const appointment = { id: 9, patient_id: 2, patient_name: 'Ana Patient', physician_id: 3, physician_name: 'Dr. One', starts_at: '2025-02-02T12:00:00Z', reason: 'Control', status: 'ready_for_consultation', consultation_id: null, vital_sign_id: null }

describe('patient detail workflow', () => {
  it('shows patient data, opens vital detail and creates a consultation in context', async () => {
    useAuthStore.setState({ status: 'authenticated', user: { id: 1, email: 'doctor@example.test', display_name: 'Doctor', status: 'active', roles: ['Physician'], permissions: ['patients:read', 'patients:details', 'vitals:read', 'consultations:read', 'consultations:write', 'staff:read', 'appointments:read'] } })
    vi.mocked(apiRequest).mockImplementation(async (path, init) => {
      if (path === '/patients/2') return patient as never
      if (path === '/patients/2/vitals') return [vital] as never
      if (path === '/consultations/patients/2/consultations') return [consultation] as never
      if (path === '/appointments?patient_id=2') return [appointment] as never
      if (path === '/staff') return { items: [{ id: 3, full_name: 'Dr. One' }] } as never
      if (path === '/consultations' && init?.method === 'POST') return { ...consultation, id: 5, diagnosis: 'Nuevo diagnóstico' } as never
      if (path.startsWith('/translator/availability')) return { available: true, reason: null } as never
      if (path === '/translator/contexts' && init?.method === 'POST') return { context: { id: 'ctx-detail' }, owner_token: 'volatile' } as never
      if (path === '/translator/contexts/ctx-detail') return { id: 'ctx-detail', patient: { id: 2, display_name: 'Ana Patient' }, patient_language: { code: 'qu', label: 'Quechua' }, professional_language: { code: 'es-BO', label: 'Castellano' }, expires_at: '', lease_seconds: 120 } as never
      return [] as never
    })

    render(<PatientDetailPage />)
    expect(await screen.findByText('Ana Patient')).toBeInTheDocument()
    expect(screen.getByText('Asma')).toBeInTheDocument()
    expect(screen.getByText('Dolor')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Ver registro' }))
    expect(screen.getByRole('dialog', { name: 'Detalle de signos vitales' })).toBeInTheDocument()
    fireEvent.click(within(screen.getByRole('dialog', { name: 'Detalle de signos vitales' })).getByRole('button', { name: 'Cerrar' }))

    fireEvent.click(screen.getByRole('button', { name: 'Crear consulta' }))
    const dialog = screen.getByRole('dialog', { name: 'Crear consulta' })
    expect(await within(dialog).findByRole('button', { name: 'Grabar' })).toBeInTheDocument()
    expect(within(dialog).getByRole('combobox', { name: 'Quién habla' })).toBeInTheDocument()
    fireEvent.change(within(dialog).getByLabelText('Diagnóstico'), { target: { value: 'Nuevo diagnóstico' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Guardar consulta' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Crear consulta' })).not.toBeInTheDocument())
    expect(navigate).toHaveBeenCalledWith('/appointments')
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/ctx-detail/revoke', expect.objectContaining({ method: 'POST' })))
    expect(apiRequest).toHaveBeenCalledWith('/consultations', expect.objectContaining({ method: 'POST', body: expect.stringContaining('"patient_id":2') }))
  })

  it('offers a reliable way back to the patients list', async () => {
    useAuthStore.setState({ status: 'authenticated', user: { id: 1, email: 'doctor@example.test', display_name: 'Doctor', status: 'active', roles: ['Physician'], permissions: ['patients:read', 'patients:details'] } })
    vi.mocked(apiRequest).mockResolvedValue(patient as never)
    render(<PatientDetailPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Volver a pacientes' }))
    expect(navigate).toHaveBeenCalledWith('/patients')
  })
})
