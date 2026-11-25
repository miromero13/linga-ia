import { Link, Outlet } from 'react-router-dom'
import { useAuthStore } from '@/stores/auth-store'

const navigation = [
  { href: '/', label: 'Transcripción' },
  { href: '/admin/users', label: 'Usuarios', permission: 'users:read' },
  { href: '/staff', label: 'Personal', permission: 'staff:read' },
  { href: '/patients', label: 'Pacientes', permission: 'patients:read' },
  { href: '/consultations', label: 'Consultas', permission: 'consultations:read' },
  { href: '/appointments', label: 'Citas', permission: 'appointments:read' },
  { href: '/reports', label: 'Reportes', permission: 'reports:read' },
  { href: '/audit', label: 'Auditoría', permission: 'audit:read' },
]

export function AppShell() {
  const user = useAuthStore((state) => state.user)
  const logout = useAuthStore((state) => state.logout)

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b border-border bg-background/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-6 px-6 py-4">
          <div>
            <Link to="/" className="font-semibold tracking-tight text-foreground">LingaIA</Link>
            <p className="text-xs text-muted-foreground">Espacio de atención intercultural</p>
          </div>
          <nav className="flex flex-wrap items-center gap-1" aria-label="Navegación principal">
            {navigation
              .filter((item) => !item.permission || user?.permissions.includes(item.permission))
              .map((item) => (
                <Link
                  key={item.href}
                  to={item.href}
                  className="rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                >
                  {item.label}
                </Link>
              ))}
          </nav>
          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-muted-foreground sm:inline">{user?.display_name}</span>
            <button
              type="button"
              onClick={() => void logout()}
              className="rounded-md border border-border px-3 py-2 text-sm font-medium text-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
            >
              Cerrar sesión
            </button>
          </div>
        </div>
      </header>
      <Outlet />
    </div>
  )
}
