import { createBrowserRouter } from 'react-router-dom'
import App from '@/App'
import { AppShell } from '@/app/app-shell'
import { AccessDenied, PermissionRoute, ProtectedRoute, PublicRoute } from '@/features/auth/guards'
import { LoginPage } from '@/features/auth/pages'
import { PatientsPage } from '@/features/patients/pages'
import { PatientDetailPage } from '@/features/patients/detail-page'
import { StaffPage } from '@/features/staff/pages'
import { UsersPage } from '@/features/users/pages'
import { VitalsPage } from '@/features/vitals/pages'
import { AppointmentsPage } from '@/features/appointments/pages'
import { AuditPage, ReportsPage } from '@/features/reports/pages'
import { TranslatorPage } from '@/features/translator/translator-page'
import { StandaloneTranslatorPage } from '@/features/translator/standalone-translator-page'
import { DatasetAdminRoute, DatasetsPage } from '@/features/datasets/datasets-page'

export const router = createBrowserRouter([
  {
    element: <PublicRoute />,
    children: [{ path: '/login', element: <LoginPage /> }],
  },
  {
    element: <ProtectedRoute />,
    children: [
      { path: '/translator/:contextId', element: <TranslatorPage /> },
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <App /> },
          { path: '/translator', element: <StandaloneTranslatorPage /> },
          { element: <DatasetAdminRoute />, children: [{ path: '/datasets', element: <DatasetsPage /> }] },
          {
            element: <PermissionRoute permission="users:read" />,
            children: [{ path: '/admin/users', element: <UsersPage /> }],
          },
          {
            element: <PermissionRoute permission="staff:read" deniedRoles={['Physician']} />,
            children: [{ path: '/staff', element: <StaffPage /> }],
          },
          {
            element: <PermissionRoute permission="patients:read" deniedRoles={['Physician']} />,
            children: [{ path: '/patients', element: <PatientsPage /> }],
          },
          {
            element: <PermissionRoute permission="patients:details" />,
            children: [{ path: '/patients/:patientId', element: <PatientDetailPage /> }],
          },
          {
            element: <PermissionRoute permission="patients:write" />,
            children: [{ path: '/patients/new', element: <PatientsPage /> }],
          },
          {
            element: <PermissionRoute permission="vitals:read" />,
            children: [{ path: '/vitals', element: <VitalsPage /> }],
          },
          {
            element: <PermissionRoute permission="appointments:read" />,
            children: [{ path: '/appointments', element: <AppointmentsPage /> }],
          },
          {
            element: <PermissionRoute permission="reports:read" />,
            children: [{ path: '/reports', element: <ReportsPage /> }],
          },
          {
            element: <PermissionRoute permission="audit:read" />,
            children: [{ path: '/audit', element: <AuditPage /> }],
          },
          { path: '/access-denied', element: <AccessDenied /> },
        ],
      },
    ],
  },
])
