import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AppShell } from './app-shell'
import { useAuthStore } from '@/stores/auth-store'

const matchMedia = () => ({
  matches: false,
  media: '',
  onchange: null,
  addEventListener: vi.fn(),
  removeEventListener: vi.fn(),
  addListener: vi.fn(),
  removeListener: vi.fn(),
  dispatchEvent: vi.fn(),
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  useAuthStore.getState().clearSession()
})

describe('responsive app sidebar', () => {
  it('adds training navigation only for administrators and retains existing links', () => {
    vi.stubGlobal('matchMedia', matchMedia)
    const user = { id: 1, email: 'admin@example.com', display_name: 'Admin', status: 'active', roles: ['Administrator'], permissions: ['users:read', 'staff:read', 'reports:read', 'audit:read'] }
    useAuthStore.setState({ user })
    const { unmount } = render(<MemoryRouter><AppShell /></MemoryRouter>)
    expect(screen.getByRole('link', { name: 'Traducción IA' })).toHaveAttribute('href', '/admin/translation-training')
    expect(screen.getByRole('link', { name: 'Reconocimiento de voz' })).toHaveAttribute('href', '/admin/asr-training')
    for (const name of ['Administrativo', 'Personal clínico', 'Reportes', 'Auditoría']) expect(screen.getByRole('link', { name })).toBeInTheDocument()
    unmount()
    useAuthStore.setState({ user: { ...user, roles: ['Administrative staff'] } })
    render(<MemoryRouter><AppShell /></MemoryRouter>)
    expect(screen.queryByRole('link', { name: 'Traducción IA' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Reconocimiento de voz' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Administrativo' })).toBeInTheDocument()
  })

  it('shows only navigation allowed by the authenticated user permissions', () => {
    vi.stubGlobal('matchMedia', matchMedia)
    useAuthStore.setState({
      accessToken: 'token',
      status: 'authenticated',
      user: {
        id: 1,
        email: 'doctor@example.com',
        display_name: 'Dr. Example',
        status: 'active',
        roles: ['Physician'],
        permissions: ['patients:read', 'consultations:read', 'appointments:read'],
      },
    })

    render(
      <MemoryRouter initialEntries={['/patients']}>
        <AppShell />
      </MemoryRouter>,
    )

    expect(screen.queryByRole('link', { name: /Consultas/ })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Citas/ })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Pacientes/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Reportes/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Alternar barra lateral/ })).toBeInTheDocument()
    expect(screen.queryByText('Administración')).not.toBeInTheDocument()
    expect(document.querySelector('[data-slot="sidebar-inset"]')).toHaveClass('min-w-0')
    fireEvent.click(screen.getByRole('button', { name: 'Abrir perfil de usuario' }))
    expect(screen.getByText('Dr. Example')).toBeInTheDocument()
    expect(screen.getByText('Médico')).toBeInTheDocument()
  })

  it('shows only transcription and appointments for nursing staff', () => {
    vi.stubGlobal('matchMedia', matchMedia)
    useAuthStore.setState({
      accessToken: 'token',
      status: 'authenticated',
      user: { id: 2, email: 'nurse@example.com', display_name: 'Nurse', status: 'active', roles: ['Nurse'], permissions: ['patients:read', 'staff:read', 'appointments:read', 'vitals:read', 'vitals:write'] },
    })
    render(<MemoryRouter initialEntries={['/appointments']}><AppShell /></MemoryRouter>)
    expect(screen.getAllByRole('link', { name: /Transcripción/ }).length).toBeGreaterThan(0)
    expect(screen.getAllByRole('link', { name: /Citas/ }).length).toBeGreaterThan(0)
    expect(screen.queryByRole('link', { name: /Pacientes/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Personal clínico/ })).not.toBeInTheDocument()
    expect(screen.queryByText('Administración')).not.toBeInTheDocument()
  })
})
