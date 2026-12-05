import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { apiRequest } from '@/lib/api-client'
import { PatientsPage } from './pages'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
vi.mock('react-router-dom', () => ({ Link: ({ children, ...props }: React.PropsWithChildren<Record<string, unknown>>) => <a {...props}>{children}</a> }))
afterEach(() => { cleanup(); vi.resetAllMocks() })

describe('patient registration', () => {
  it('shows a rejected registration response without changing the displayed patient list', async () => {
    const existing = { id: 1, identity_type: 'National ID', identity_number: 'A1', first_name: 'Ana', last_name: 'Patient', birth_date: '1990-01-01', sex: 'female', phone: null, origin: 'Cusco', maternal_language: 'Quechua', background: null, status: 'active' }
    vi.mocked(apiRequest).mockResolvedValueOnce({ items: [existing], total: 1 }).mockRejectedValueOnce(new Error('Ya existe un paciente con esa identidad.'))
    render(<PatientsPage />)
    expect(await screen.findByText(/Ana Patient/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Crear paciente' }))
    for (const [label, value] of [['Tipo de documento', 'National ID'], ['Número de documento', 'A1'], ['Nombre', 'Ana'], ['Apellido', 'Patient'], ['Sexo', 'female'], ['Origen', 'Cusco']]) fireEvent.change(screen.getByLabelText(label), { target: { value } })
    expect(screen.getByRole('combobox', { name: 'Lengua materna' })).toHaveTextContent('Quechua')
    fireEvent.click(screen.getByRole('button', { name: 'Fecha de nacimiento' }))
    const calendar = screen.getByRole('grid')
    fireEvent.click(within(calendar).getAllByRole('button')[0])
    fireEvent.click(within(screen.getByRole('dialog', { name: 'Crear paciente' })).getByRole('button', { name: 'Crear paciente' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Ya existe un paciente con esa identidad.')
    expect(screen.getAllByText(/Ana Patient/)).toHaveLength(1)
    expect(apiRequest).toHaveBeenNthCalledWith(2, '/patients', expect.objectContaining({ method: 'POST' }))
  })
})
