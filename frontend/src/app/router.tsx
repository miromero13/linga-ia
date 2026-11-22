import { createBrowserRouter } from 'react-router-dom'
import App from '@/App'
import { AppShell } from '@/app/app-shell'
import { AccessDenied, PermissionRoute, ProtectedRoute, PublicRoute } from '@/features/auth/guards'
import { LoginPage } from '@/features/auth/pages'
import { PatientsPage } from '@/features/patients/pages'
import { StaffPage } from '@/features/staff/pages'
import { UsersPage } from '@/features/users/pages'
import { VitalsPage } from '@/features/vitals/pages'

export const router = createBrowserRouter([
  {
    element: <PublicRoute />,
    children: [{ path: '/login', element: <LoginPage /> }],
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <App /> },
          {
            element: <PermissionRoute permission="users:read" />,
            children: [{ path: '/admin/users', element: <UsersPage /> }],
          },
          {
            element: <PermissionRoute permission="staff:read" />,
            children: [{ path: '/staff', element: <StaffPage /> }],
          },
          {
            element: <PermissionRoute permission="patients:read" />,
            children: [{ path: '/patients', element: <PatientsPage /> }],
          },
          {
            element: <PermissionRoute permission="patients:write" />,
            children: [{ path: '/patients/new', element: <PatientsPage /> }],
          },
          {
            element: <PermissionRoute permission="vitals:read" />,
            children: [{ path: '/vitals', element: <VitalsPage /> }],
          },
          { path: '/access-denied', element: <AccessDenied /> },
        ],
      },
    ],
  },
])
