import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { ApiError, apiRequest } from '@/lib/api-client'
import { getAuditEvents, getReportSummary } from './reports/api'
import { AuditPage, ReportsPage } from './reports/pages'

vi.mock('@/lib/api-client', async (importOriginal) => ({ ...await importOriginal<typeof import('@/lib/api-client')>(), apiRequest: vi.fn() }))
afterEach(() => { cleanup(); vi.resetAllMocks() })

const summary = { from_date: null, to_date: null, language: null, staff_id: null, total_appointments: 4, scheduled_appointments: 3, cancelled_appointments: 1, total_consultations: 2, by_language: [{ language: 'Quechua', consultations: 2 }], by_staff: [{ staff_id: 7, staff_name: 'Ana', consultations: 2 }] }

describe('report and audit API', () => {
  it('sends only provided summary filters and returns backend totals', async () => {
    vi.mocked(apiRequest).mockResolvedValue(summary)
    await expect(getReportSummary({ fromDate: '2025-01-01', toDate: '', language: 'Quechua', staffId: '7' })).resolves.toEqual(summary)
    expect(apiRequest).toHaveBeenCalledWith('/reports/summary?from_date=2025-01-01&language=Quechua&staff_id=7')
  })
  it('requests the selected audit page and page size', async () => {
    const response = { items: [], page: 2, page_size: 25, total: 30 }
    vi.mocked(apiRequest).mockResolvedValue(response)
    await expect(getAuditEvents(2, 25, 'view-secret')).resolves.toEqual(response)
    expect(apiRequest).toHaveBeenCalledWith('/audit?page=2&page_size=25', { headers: { 'X-Audit-View-Key': 'view-secret' } })
  })
})

describe('reports and audit pages', () => {
  it('renders summary totals and grouped language/staff results and applies filters', async () => {
    vi.mocked(apiRequest).mockResolvedValue(summary)
    render(<ReportsPage />)
    expect(await screen.findByText('Quechua')).toBeInTheDocument()
    expect(screen.getByText('Atenciones por personal')).toBeInTheDocument()
    expect(screen.getAllByText('4').length).toBeGreaterThan(0)
    fireEvent.change(screen.getByLabelText('Desde'), { target: { value: '2025-01-01' } })
    fireEvent.click(screen.getByRole('button', { name: 'Aplicar filtros' }))
    expect(await screen.findByText('Ana')).toBeInTheDocument()
    expect(apiRequest).toHaveBeenLastCalledWith('/reports/summary?from_date=2025-01-01')
  })
  it('renders paginated audit events with masked resource value and can advance pages', async () => {
    vi.mocked(apiRequest).mockResolvedValue({ items: [{ id: 1, actor_id: 2, action: 'certificate.generated', resource: 'patient:***42', result: 'success', occurred_at: '2025-01-01T10:00:00Z' }], page: 1, page_size: 1, total: 2 })
    render(<AuditPage />)
    fireEvent.change(screen.getByLabelText('Clave de visualización'), { target: { value: 'view-secret' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ver bitácora' }))
    expect(await screen.findByText('patient:***42')).toBeInTheDocument()
    expect(screen.getByText('certificate.generated')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Siguiente' }))
    expect(await screen.findByText(/Página\s+2\s+de\s+2/)).toBeInTheDocument()
    expect(apiRequest).toHaveBeenLastCalledWith('/audit?page=2&page_size=25', { headers: { 'X-Audit-View-Key': 'view-secret' } })
  })
  it('shows loading and forbidden states', async () => {
    let rejectRequest: ((error: unknown) => void) | undefined
    vi.mocked(apiRequest).mockImplementation(() => new Promise((_, reject) => { rejectRequest = reject }))
    render(<AuditPage />)
    fireEvent.change(screen.getByLabelText('Clave de visualización'), { target: { value: 'view-secret' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ver bitácora' }))
    expect(screen.getByRole('status')).toHaveTextContent('Cargando bitácora')
    rejectRequest?.(new ApiError('Forbidden', 403))
    expect(await screen.findByRole('alert')).toHaveTextContent('No tenés permiso para consultar esta información.')
  })
})
