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

export function PermissionRoute({ permission }: { permission: string }) {
  const permissions = useAuthStore((state) => state.user?.permissions ?? [])
  return permissions.includes(permission) ? <Outlet /> : <AccessDenied />
}

export function AccessDenied() {
  return (
    <main className="min-h-screen bg-slate-950 px-6 py-16 text-slate-100">
      <div className="mx-auto max-w-xl rounded-2xl border border-red-400/30 bg-slate-900 p-8 shadow-xl">
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-red-300">403</p>
        <h1 className="mt-3 text-3xl font-semibold">Access denied</h1>
        <p className="mt-3 text-slate-300">Your account does not have permission to view this area.</p>
      </div>
    </main>
  )
}

function LoadingState() {
  return (
    <main className="grid min-h-screen place-items-center bg-slate-950 text-slate-200">
      <p role="status">Checking session…</p>
    </main>
  )
}

export function GuardedContent({ children }: { children: ReactNode }) {
  return <>{children}</>
}
