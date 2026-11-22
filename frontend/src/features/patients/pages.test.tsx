import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { apiRequest } from '@/lib/api-client'
import { PatientsPage } from './pages'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
afterEach(() => { cleanup(); vi.resetAllMocks() })

describe('patient registration', () => {
  it('shows a rejected registration response without changing the displayed patient list', async () => {
    const existing = { id: 1, identity_type: 'National ID', identity_number: 'A1', first_name: 'Ana', last_name: 'Patient', birth_date: '1990-01-01', sex: 'female', phone: null, origin: 'Cusco', maternal_language: 'Quechua', background: null, status: 'active' }
    vi.mocked(apiRequest).mockResolvedValueOnce({ items: [existing], total: 1 }).mockRejectedValueOnce(new Error('A patient with this identity already exists.'))
    render(<PatientsPage />)
    expect(await screen.findByText(/Ana Patient/)).toBeInTheDocument()
    for (const [label, value] of [['Identity type', 'National ID'], ['Identity number', 'A1'], ['First name', 'Ana'], ['Last name', 'Patient'], ['Birth date', '1990-01-01'], ['Sex', 'female'], ['Origin', 'Cusco'], ['Maternal language', 'Quechua']]) fireEvent.change(screen.getByLabelText(label), { target: { value } })
    fireEvent.click(screen.getByRole('button', { name: 'Register patient' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('A patient with this identity already exists.')
    expect(screen.getAllByText(/Ana Patient/)).toHaveLength(1)
    expect(apiRequest).toHaveBeenNthCalledWith(2, '/patients', expect.objectContaining({ method: 'POST' }))
  })
})
