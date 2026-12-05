import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { StandaloneTranslatorPage } from './standalone-translator-page'
import { TranslatorPage } from './translator-page'
import { useAuthStore } from '@/stores/auth-store'
import { apiRequest } from '@/lib/api-client'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))

const context = { context: { id: 'standalone-1' }, owner_token: 'owner-secret' }

afterEach(() => { cleanup(); vi.clearAllMocks(); useAuthStore.getState().clearSession() })

describe('standalone administrative translator', () => {
  it('rejects other roles directly and does not create a context', () => {
    useAuthStore.setState({ status: 'authenticated', user: { id: 4, email: 'doctor@example.com', display_name: 'Doctor', status: 'active', roles: ['Physician'], permissions: [] } })
    render(<StandaloneTranslatorPage />)
    expect(screen.getByText('Acceso denegado')).toBeInTheDocument()
    expect(apiRequest).not.toHaveBeenCalled()
  })

  it('allows Administrator direct access and renders a full-width standalone workspace without nested main landmarks', async () => {
    useAuthStore.setState({ status: 'authenticated', user: { id: 6, email: 'administrator@example.com', display_name: 'Administrator', status: 'active', roles: ['Administrator'], permissions: [] } })
    vi.mocked(apiRequest).mockImplementation(async (path) => path === '/translator/contexts' ? context as never : ({ id: 'standalone-1', patient_language: { code: 'qu', label: 'Quechua' }, professional_language: { code: 'es-BO', label: 'Castellano' }, expires_at: '', lease_seconds: 60 } as never))
    const { container } = render(<StandaloneTranslatorPage />)
    await screen.findByRole('heading', { name: 'Traducción' })
    expect(container.querySelector('main')).toHaveClass('w-full')
    expect(container.querySelectorAll('main')).toHaveLength(1)
    expect(screen.getByLabelText('Espacio de traducción')).toBeInTheDocument()
    expect(screen.getByText('La traducción aparecerá aquí cuando termine una intervención.')).toBeInTheDocument()
  })

  it('keeps the clinical inline translator compact and without a main landmark', () => {
    const { container } = render(<TranslatorPage contextId="clinical-1" workflow="vitals" inline />)
    expect(container.querySelector('main')).toBeNull()
    expect(screen.getByRole('region', { name: 'Traductor clínico' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Grabar' })).toBeInTheDocument()
  })

  it('creates a standalone context using only the selected language and revokes it on unmount', async () => {
    useAuthStore.setState({ status: 'authenticated', user: { id: 5, email: 'admin@example.com', display_name: 'Admin', status: 'active', roles: ['Administrative staff'], permissions: [] } })
    vi.mocked(apiRequest).mockImplementation(async (path) => path === '/translator/contexts' ? context as never : ({ id: 'standalone-1', patient_language: { code: 'qu', label: 'Quechua' }, professional_language: { code: 'es-BO', label: 'Castellano' }, expires_at: '', lease_seconds: 60 } as never))
    const { unmount } = render(<StandaloneTranslatorPage />)
    await screen.findByRole('heading', { name: 'Traductor' })
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts', { method: 'POST', body: JSON.stringify({ workflow: 'standalone', patient_language: 'qu' }) }))
    await waitFor(() => expect(screen.getByRole('button', { name: /Habla Quechua/ })).toBeEnabled())
    unmount()
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/standalone-1/revoke', expect.objectContaining({ method: 'POST', body: JSON.stringify({ owner_token: 'owner-secret' }) }), false))
  })
})
