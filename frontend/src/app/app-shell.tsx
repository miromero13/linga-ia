import { Link, Outlet } from 'react-router-dom'
import { useAuthStore } from '@/stores/auth-store'

const navigation = [
  { href: '/', label: 'Transcription' },
  { href: '/admin/users', label: 'Users', permission: 'users:read' },
  { href: '/staff', label: 'Staff', permission: 'staff:read' },
  { href: '/patients', label: 'Patients', permission: 'patients:read' },
]

export function AppShell() {
  const user = useAuthStore((state) => state.user)
  const logout = useAuthStore((state) => state.logout)

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/90">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-6 px-6 py-4">
          <div>
            <Link to="/" className="font-semibold tracking-wide">LingaIA</Link>
            <p className="text-xs text-slate-400">Intercultural care workspace</p>
          </div>
          <nav className="flex flex-wrap items-center gap-3" aria-label="Main navigation">
            {navigation
              .filter((item) => !item.permission || user?.permissions.includes(item.permission))
              .map((item) => (
                <Link key={item.href} to={item.href} className="rounded-md px-3 py-2 text-sm text-slate-300 hover:bg-slate-800 hover:text-white">
                  {item.label}
                </Link>
              ))}
          </nav>
          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-slate-400 sm:inline">{user?.display_name}</span>
            <button type="button" onClick={() => void logout()} className="rounded-md border border-slate-700 px-3 py-2 text-sm text-slate-200 hover:bg-slate-800">
              Sign out
            </button>
          </div>
        </div>
      </header>
      <Outlet />
    </div>
  )
}
