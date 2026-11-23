import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { ProtectedRoute, PermissionRoute } from '@/features/auth/guards'
import { useAuthStore } from '@/stores/auth-store'


afterEach(() => {
  cleanup()
  useAuthStore.getState().clearSession()
})

describe('route guards', () => {
  it('redirects unauthenticated direct navigation to login', async () => {
    useAuthStore.setState({ status: 'unauthenticated', accessToken: null, user: null })
    render(
      <MemoryRouter initialEntries={['/private']}>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route path="/private" element={<p>private content</p>} />
          </Route>
          <Route path="/login" element={<p>login screen</p>} />
        </Routes>
      </MemoryRouter>,
    )

    expect(screen.getByText('login screen')).toBeInTheDocument()
    expect(screen.queryByText('private content')).not.toBeInTheDocument()
  })

  it('renders an access-denied state when permission is missing', () => {
    useAuthStore.getState().setSession('token', {
      id: 1,
      email: 'nurse@example.com',
      display_name: 'Nurse',
      status: 'active',
      roles: ['Nurse'],
      permissions: ['patients:read'],
    })
    render(
      <MemoryRouter initialEntries={['/admin']}>
        <Routes>
          <Route element={<PermissionRoute permission="users:read" />}>
            <Route path="/admin" element={<Outlet />} />
          </Route>
        </Routes>
      </MemoryRouter>,
    )

    expect(screen.getByText('Acceso denegado')).toBeInTheDocument()
  })
})
