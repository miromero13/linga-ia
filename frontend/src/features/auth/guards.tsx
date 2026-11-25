import { useEffect, type ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuthStore } from '@/stores/auth-store'

export function PublicRoute() {
  const status = useAuthStore((state) => state.status)
  const hydrateSession = useAuthStore((state) => state.hydrateSession)

  useEffect(() => {
    if (status === 'unknown') void hydrateSession()
  }, [hydrateSession, status])

  if (status === 'unknown') return <LoadingState />
  return status === 'authenticated' ? <Navigate to="/" replace /> : <Outlet />
}

export function ProtectedRoute() {
  const status = useAuthStore((state) => state.status)
  const hydrateSession = useAuthStore((state) => state.hydrateSession)
  const location = useLocation()

  useEffect(() => {
    if (status === 'unknown') void hydrateSession()
  }, [hydrateSession, status])

  if (status === 'unknown') return <LoadingState />
  if (status === 'unauthenticated') {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <Outlet />
}

export function PermissionRoute({ permission, deniedRoles = [] }: { permission: string; deniedRoles?: string[] }) {
  const user = useAuthStore((state) => state.user)
  const permissions = user?.permissions ?? []
  const roleDenied = user?.roles.some((role) => deniedRoles.includes(role)) ?? false
  return permissions.includes(permission) && !roleDenied ? <Outlet /> : <AccessDenied />
}

export function AccessDenied() {
  return (
    <main className="min-h-screen bg-background px-6 py-16 text-foreground">
      <div className="mx-auto max-w-xl rounded-xl border border-destructive/30 bg-card p-8 shadow-sm">
        <h1 className="mt-3 text-xl font-semibold tracking-tight">Acceso denegado</h1>
        <p className="mt-3 text-muted-foreground">Tu cuenta no tiene permiso para ver esta sección.</p>
      </div>
    </main>
  )
}

function LoadingState() {
  return (
    <main className="grid min-h-screen place-items-center bg-background text-foreground">
      <p role="status" className="text-sm text-muted-foreground">Verificando sesión…</p>
    </main>
  )
}

export function GuardedContent({ children }: { children: ReactNode }) {
  return <>{children}</>
}
