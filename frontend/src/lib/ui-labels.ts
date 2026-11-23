const roleLabels: Record<string, string> = {
  Administrator: 'Administrador',
  Physician: 'Médico',
  Nurse: 'Enfermero/a',
  'Administrative staff': 'Personal administrativo',
  Patient: 'Paciente',
}

export function roleLabel(role: string): string {
  return roleLabels[role] ?? role
}

export function statusLabel(status: string): string {
  return status === 'active' ? 'Activo' : status === 'inactive' ? 'Inactivo' : status
}

export function roleKey(label: string): string {
  const entry = Object.entries(roleLabels).find(([, translated]) => translated === label)
  return entry?.[0] ?? label
}
