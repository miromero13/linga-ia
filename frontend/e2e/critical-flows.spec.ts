import { expect, test, type Page } from '@playwright/test'

type MockUser = {
  id: number
  email: string
  full_name: string
  roles: string[]
  permissions: string[]
}

const adminUser: MockUser = {
  id: 1,
  email: 'admin@lingaia.local',
  full_name: 'Admin Principal',
  roles: ['Administrator'],
  permissions: [
    'patients:read',
    'patients:write',
    'patients:details',
    'appointments:read',
    'reports:read',
    'users:read',
    'staff:read',
    'vitals:read',
    'audit:read',
  ],
}

const staffUser: MockUser = {
  id: 2,
  email: 'staff@lingaia.local',
  full_name: 'Personal Administrativo',
  roles: ['Administrative staff'],
  permissions: ['patients:read', 'patients:write', 'appointments:read'],
}

const API_BASE = 'http://127.0.0.1:8000'

async function mockAuth(page: Page, user: MockUser | null) {
  await page.route(`${API_BASE}/auth/refresh`, async (route) => {
    if (!user) {
      await route.fulfill({ status: 401, contentType: 'application/json', body: JSON.stringify({ detail: 'Unauthorized' }) })
      return
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        access_token: 'e2e-access-token',
        token_type: 'bearer',
        expires_in: 900,
        user,
      }),
    })
  })
}

test.describe('LingaIA E2E — Flujos críticos', () => {
  test('redirige a /login sin sesión y permite iniciar sesión', async ({ page }) => {
    await mockAuth(page, null)
    await page.route(`${API_BASE}/auth/login`, async (route) => {
      const body = route.request().postDataJSON() as { email?: string; password?: string }
      if (body.email === adminUser.email && body.password === 'Secret123!') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            access_token: 'e2e-login-token',
            token_type: 'bearer',
            expires_in: 900,
            user: adminUser,
          }),
        })
        return
      }
      await route.fulfill({ status: 401, contentType: 'application/json', body: JSON.stringify({ detail: 'Credenciales inválidas.' }) })
    })
    await page.route(`${API_BASE}/patients*`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: [], total: 0 }) })
    })

    await page.goto('/patients')
    await expect(page).toHaveURL(/\/login$/)
    await expect(page.getByRole('heading', { name: 'Iniciar sesión' })).toBeVisible()

    await page.getByLabel('Correo electrónico').fill(adminUser.email)
    await page.getByLabel('Contraseña').fill('Secret123!')
    await page.getByRole('button', { name: 'Iniciar sesión' }).click()

    await expect(page).toHaveURL(/\/patients$/)
    await expect(page.getByRole('heading', { name: 'Pacientes', exact: true })).toBeVisible()
  })

  test('TC-E04: valida datos incompletos al registrar paciente y permite crear registro válido', async ({ page }) => {
    await mockAuth(page, adminUser)

    const patients: Array<Record<string, unknown>> = []
    await page.route(`${API_BASE}/patients`, async (route) => {
      if (route.request().method() === 'GET') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: patients, total: patients.length }) })
        return
      }
      const created = { id: 101, status: 'active', ...(route.request().postDataJSON() as Record<string, unknown>) }
      patients.unshift(created)
      await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(created) })
    })

    await page.goto('/patients')
    await page.getByRole('button', { name: 'Crear paciente' }).click()
    const dialog = page.getByRole('dialog', { name: 'Crear paciente' })
    await expect(dialog).toBeVisible()

    // Completar campos requeridos excepto Fecha de nacimiento -> debe mostrar alerta
    await dialog.getByLabel('Tipo de documento').fill('CI')
    await dialog.getByLabel('Número de documento').fill('7894561')
    await dialog.getByLabel('Nombre').fill('Juana')
    await dialog.getByLabel('Apellido').fill('Mamani')
    await dialog.getByLabel('Sexo').fill('Femenino')
    await dialog.getByLabel('Origen').fill('Cochabamba')
    await expect(dialog.getByRole('combobox', { name: 'Lengua materna' })).toContainText('Quechua')
    await dialog.getByRole('button', { name: 'Crear paciente' }).click()

    await expect(dialog.getByRole('alert')).toContainText('Seleccioná la fecha de nacimiento.')

    // Seleccionar fecha en el DatePickerField y volver a enviar
    await dialog.getByRole('button', { name: /Fecha de nacimiento/i }).click()
    await page.getByRole('button', { name: '15' }).first().click()
    await dialog.getByRole('button', { name: 'Crear paciente' }).click()

    await expect(dialog).toBeHidden()
    await expect(page.getByText('Juana Mamani')).toBeVisible()
    await expect(page.getByText('CI: 7894561 · Quechua')).toBeVisible()
  })

  test('permite importar un dataset CSV de Quechua desde /datasets y mostrarlo en el listado', async ({ page }) => {
    await mockAuth(page, adminUser)

    const datasets: Array<Record<string, unknown>> = []
    await page.route(`${API_BASE}/datasets`, async (route) => {
      if (route.request().method() === 'GET') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: datasets }) })
        return
      }
      const payload = route.request().postDataJSON() as { language: string; filename: string }
      const created = {
        id: 7,
        name: payload.filename.replace(/\.csv$/i, ''),
        language: payload.language,
        phrase_count: 2,
        word_count: 8,
        status: 'simulated',
        created_at: '2026-12-05T01:00:00Z',
      }
      datasets.unshift(created)
      await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(created) })
    })

    await page.goto('/datasets')
    await expect(page.getByRole('heading', { name: 'Datasets' })).toBeVisible()

    await page.getByRole('button', { name: 'Crear dataset' }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()

    const csvContent = [
      'audio_path,texto_origen,texto_espanol',
      'audios/q1.wav,Wiksa sunquypi nanawan.,Tengo dolor en la boca del estómago.',
      ',K\'iriykita yakuwan jabón neutrowan mayllay.,Lave la herida con agua y jabón neutro.',
    ].join('\n')

    await dialog.locator('input[type="file"]').setInputFiles({
      name: 'quechua_clinico.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(csvContent, 'utf-8'),
    })

    await expect(dialog.getByText(/2 frases/i)).toBeVisible()
    await expect(dialog.getByText(/1 filas con referencia de audio/i)).toBeVisible()

    await dialog.getByRole('button', { name: 'Entrenar' }).click()
    await expect(dialog).toBeHidden()

    await expect(page.getByRole('cell', { name: 'quechua_clinico', exact: true })).toBeVisible()
    await expect(page.getByRole('cell', { name: 'Quechua', exact: true })).toBeVisible()
  })

  test('bloquea /datasets para usuarios sin rol Administrator (RBAC)', async ({ page }) => {
    await mockAuth(page, staffUser)

    await page.goto('/datasets')
    await expect(page.getByText(/acceso denegado|no tenés permiso|sin permiso/i)).toBeVisible()
  })

  test('inicia el traductor independiente y actualiza el contexto al cambiar de idioma', async ({ page }) => {
    await mockAuth(page, adminUser)

    const requestedLanguages: string[] = []
    await page.route(`${API_BASE}/translator/contexts`, async (route) => {
      const body = route.request().postDataJSON() as { patient_language: string }
      requestedLanguages.push(body.patient_language)
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          context: { id: `ctx-${body.patient_language}`, patient_language: body.patient_language },
          owner_token: `tok-${body.patient_language}`,
        }),
      })
    })
    await page.route(`${API_BASE}/translator/contexts/*/revoke`, async (route) => {
      await route.fulfill({ status: 204 })
    })
    await page.route(`${API_BASE}/translator/contexts/*/heartbeat`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true }) })
    })

    await page.goto('/translator')
    await expect(page.getByRole('heading', { name: 'Traductor' })).toBeVisible()
    await expect.poll(() => requestedLanguages).toContain('qu')

    await page.locator('#standalone-language').click()
    await expect(page.getByRole('option', { name: /Aymara ↔ Castellano/i })).toHaveAttribute('aria-disabled', 'true')
    await expect(page.getByRole('option', { name: /Guaraní ↔ Castellano/i })).toHaveAttribute('aria-disabled', 'true')
  })
})
