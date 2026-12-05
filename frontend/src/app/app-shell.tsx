import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import type { LucideIcon } from 'lucide-react'
import {
  BarChart3,
  CalendarDays,
  Database,
  FileText,
  LayoutDashboard,
  Languages,
  LogOut,
  ShieldCheck,
  UserRound,
  Users,
} from 'lucide-react'
import { useAuthStore } from '@/stores/auth-store'
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarInset,
  SidebarTrigger,
} from '@/components/ui/sidebar'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'

type NavigationItem = {
  href: string
  label: string
  icon: LucideIcon
  permission?: string
  role?: string
}

const primaryNavigation: NavigationItem[] = [
  { href: '/', label: 'Inicio', icon: LayoutDashboard },
  { href: '/appointments', label: 'Citas', icon: CalendarDays, permission: 'appointments:read' },
  { href: '/patients', label: 'Pacientes', icon: UserRound, permission: 'patients:read' },
  { href: '/translator', label: 'Traductor', icon: Languages, role: 'translator' },
  { href: '/datasets', label: 'Datasets', icon: Database, role: 'Administrator' },
]

const EMPTY_PERMISSIONS: string[] = []

const roleLabels: Record<string, string> = {
  Administrator: 'Administrador',
  Physician: 'Médico',
  Nurse: 'Enfermería',
  'Administrative staff': 'Personal administrativo',
  Patient: 'Paciente',
}

const administrationNavigation: NavigationItem[] = [
  { href: '/admin/users', label: 'Administrativo', icon: Users, permission: 'users:read' },
  { href: '/staff', label: 'Personal clínico', icon: FileText, permission: 'staff:read' },
  { href: '/reports', label: 'Reportes', icon: BarChart3, permission: 'reports:read' },
  { href: '/audit', label: 'Auditoría', icon: ShieldCheck, permission: 'audit:read' },
]

function visibleNavigationItems(items: NavigationItem[], user: ReturnType<typeof useAuthStore.getState>['user']) {
  const permissions = user?.permissions ?? EMPTY_PERMISSIONS
  const isClinicalStaff = user?.roles.some((role) => role === 'Physician' || role === 'Nurse') ?? false
  return items.filter((item) => (!item.permission || permissions.includes(item.permission)) && (!item.role || (item.role === 'translator' ? user?.roles.some((role) => role === 'Administrative staff' || role === 'Administrator') : user?.roles.includes(item.role))) && !(isClinicalStaff && (item.href === '/patients' || item.href === '/staff')))
}

function SidebarNavigation({ items, pathname }: { items: NavigationItem[]; pathname: string }) {
  return (
    <SidebarMenu>
      {items.map((item) => {
        const isActive = item.href === '/' ? pathname === '/' : pathname.startsWith(item.href)
        const Icon = item.icon
        return (
          <SidebarMenuItem key={item.href}>
            <SidebarMenuButton
              render={<NavLink to={item.href} />}
              isActive={isActive}
              tooltip={item.label}
            >
              <Icon />
              <span>{item.label}</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        )
      })}
    </SidebarMenu>
  )
}

function SidebarSection({ label, items, pathname }: { label: string; items: NavigationItem[]; pathname: string }) {
  const user = useAuthStore((state) => state.user)
  const visibleItems = visibleNavigationItems(items, user)
  if (visibleItems.length === 0) return null
  return <SidebarGroup className="px-4 py-2 group-data-[collapsible=icon]:px-2"><SidebarGroupLabel>{label}</SidebarGroupLabel><SidebarGroupContent><SidebarNavigation items={visibleItems} pathname={pathname} /></SidebarGroupContent></SidebarGroup>
}

export function AppShell() {
  const user = useAuthStore((state) => state.user)
  const logout = useAuthStore((state) => state.logout)
  const pathname = useLocation().pathname

  return (
    <SidebarProvider>
      <Sidebar collapsible="offcanvas" variant="sidebar">
        <SidebarHeader className="h-16 flex-row items-center border-b border-sidebar-border px-2 py-3">
          <Link to="/" className="flex items-center gap-3 rounded-md px-2 py-2 outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring">
            <span className="flex size-9 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
              <LayoutDashboard className="size-4" aria-hidden="true" />
            </span>
            <span className="flex min-w-0 flex-col group-data-[collapsible=icon]:hidden">
              <span className="truncate font-semibold tracking-tight">LingaIA</span>
              <span className="truncate text-xs text-sidebar-foreground/70">Atención intercultural</span>
            </span>
          </Link>
        </SidebarHeader>
        <SidebarContent>
          <SidebarSection label="Atención" items={primaryNavigation} pathname={pathname} />
          <SidebarSection label="Administración" items={administrationNavigation} pathname={pathname} />
        </SidebarContent>
      </Sidebar>
      <SidebarInset>
        <header className="sticky top-0 z-40 flex h-16 items-center gap-3 border-b border-border bg-background/95 px-3 py-3 backdrop-blur md:px-4">
          <SidebarTrigger />
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-foreground">Espacio de atención intercultural</p>
            <p className="hidden truncate text-xs text-muted-foreground sm:block">Gestión clínica y comunicación con pacientes</p>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <button
                  type="button"
                  aria-label="Abrir perfil de usuario"
                  className="ml-auto rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                />
              }
            >
              <Avatar>
                <AvatarFallback>{user?.display_name?.slice(0, 2).toUpperCase() || 'US'}</AvatarFallback>
              </Avatar>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-64">
              <div className="px-1.5 py-1">
                <p className="truncate text-sm font-medium text-foreground">{user?.display_name || 'Usuario'}</p>
                <p className="truncate text-xs text-muted-foreground">
                  {user?.roles.map((role) => roleLabels[role] || role).join(' · ') || 'Sin rol asignado'}
                </p>
              </div>
              <DropdownMenuSeparator />
              <DropdownMenuItem onClick={() => void logout()}>
                <LogOut />
                Cerrar sesión
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </header>
        <Outlet />
      </SidebarInset>
    </SidebarProvider>
  )
}
