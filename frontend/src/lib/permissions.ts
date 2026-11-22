import { useAuthStore } from '@/stores/auth-store'

export function hasPermission(permission: string): boolean {
  return useAuthStore.getState().user?.permissions.includes(permission) ?? false
}

export function hasAnyPermission(permissions: string[]): boolean {
  return permissions.some(hasPermission)
}
