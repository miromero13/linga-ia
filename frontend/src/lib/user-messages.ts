const apiMessages: Record<string, string> = {
  'Invalid email or password.': 'El correo electrónico o la contraseña no son válidos.',
  'Refresh session required.': 'Se necesita una sesión para actualizar las credenciales.',
  'A user with this email already exists.': 'Ya existe un usuario con ese correo electrónico.',
  'One or more roles are invalid.': 'Uno o más roles no son válidos.',
  'User not found.': 'No se encontró el usuario.',
  'A patient with this identity already exists.': 'Ya existe un paciente con esa identidad.',
  'Patient not found.': 'No se encontró el paciente.',
}

export function userMessage(message: string, fallback: string): string {
  return apiMessages[message] ?? (message || fallback)
}
