import { expect, test, type Page } from '@playwright/test'

type MockUser = {
  id: number
  email: string
  display_name: string
  status: string
  roles: string[]
  permissions: string[]
}

const API_BASE = 'http://127.0.0.1:8000'

const adminUser: MockUser = {
  id: 1,
  email: 'admin@lingaia.local',
  display_name: 'Administrador Local',
  status: 'active',
  roles: ['Administrator'],
  permissions: [
    'patients:read',
    'patients:write',
    'patients:details',
    'appointments:read',
    'appointments:write',
    'reports:read',
    'users:read',
    'users:write',
    'staff:read',
    'staff:write',
    'vitals:read',
    'audit:read',
  ],
}

const physicianUser: MockUser = {
  id: 2,
  email: 'medico.demo@lingaia.local',
  display_name: 'Dr. Mateo Salazar',
  status: 'active',
  roles: ['Physician'],
  permissions: ['patients:details', 'vitals:read', 'consultations:read', 'consultations:write', 'appointments:read'],
}

const nurseUser: MockUser = {
  id: 3,
  email: 'enfermeria.demo@lingaia.local',
  display_name: 'Enf. Rosa Mamani',
  status: 'active',
  roles: ['Nurse'],
  permissions: ['patients:read', 'vitals:read', 'vitals:write', 'staff:read', 'appointments:read'],
}

async function mockAuth(page: Page, user: MockUser) {
  await page.route(`${API_BASE}/auth/refresh`, async (route) => {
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

test.describe('LingaIA E2E — Inicio por roles, gestión y reportes PDF', () => {
  test('Inicio de Administrador muestra dashboard operativo, oculta vista Reportes y descarga PDF', async ({ page }) => {
    await mockAuth(page, adminUser)

    await page.route(`${API_BASE}/reports/summary*`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          from_date: null,
          to_date: null,
          language: null,
          staff_id: null,
          total_appointments: 9,
          scheduled_appointments: 5,
          cancelled_appointments: 1,
          total_consultations: 3,
          by_language: [{ language: 'Quechua', consultations: 3 }],
          by_staff: [{ staff_id: 2, staff_name: 'Dr. Mateo Salazar', consultations: 3 }],
        }),
      })
    })
    await page.route(`${API_BASE}/appointments*`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
    })
    await page.route(`${API_BASE}/patients*`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: [], total: 14 }) })
    })
    await page.route(`${API_BASE}/staff*`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: [], total: 4 }) })
    })

    await page.goto('/')
    await expect(page.getByRole('heading', { name: /Bienvenido, Administrador Local/ })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Atenciones por lengua' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Atenciones por personal' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Reportes' })).toHaveCount(0)

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Descargar reporte' }).click(),
    ])
    expect(download.suggestedFilename()).toMatch(/^reporte-operativo-\d{4}-\d{2}-\d{2}\.pdf$/)
  })

  test('Inicio de Médico prioriza pacientes listos para consulta con acceso directo a ficha', async ({ page }) => {
    await mockAuth(page, physicianUser)
    await page.route(`${API_BASE}/appointments*`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: 21,
            patient_id: 88,
            patient_name: 'Lucía Huamán',
            physician_id: 2,
            physician_name: 'Dr. Mateo Salazar',
            nurse_id: 3,
            nurse_name: 'Enf. Rosa Mamani',
            starts_at: new Date().toISOString(),
            reason: 'Control de presión arterial',
            status: 'ready_for_consultation',
            reschedule_reason: null,
            consultation_id: null,
            vital_sign_id: 12,
          },
        ]),
      })
    })

    await page.goto('/')
    await expect(page.getByRole('heading', { name: /Bienvenido, Dr\. Mateo Salazar/ })).toBeVisible()
    await expect(page.getByText('Listas para consulta')).toBeVisible()
    await expect(page.getByText('Lucía Huamán')).toBeVisible()
    await expect(page.getByRole('link', { name: 'Abrir ficha' })).toHaveAttribute('href', '/patients/88')
    await expect(page.getByText('Administración')).toHaveCount(0)
  })

  test('Inicio de Enfermería muestra cola de signos vitales', async ({ page }) => {
    await mockAuth(page, nurseUser)
    await page.route(`${API_BASE}/appointments*`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: 22,
            patient_id: 89,
            patient_name: 'José Condori',
            physician_id: 2,
            physician_name: 'Dr. Mateo Salazar',
            nurse_id: 3,
            nurse_name: 'Enf. Rosa Mamani',
            starts_at: new Date().toISOString(),
            reason: 'Dolor abdominal',
            status: 'scheduled',
            reschedule_reason: null,
            consultation_id: null,
            vital_sign_id: null,
          },
        ]),
      })
    })

    await page.goto('/')
    await expect(page.getByRole('heading', { name: /Bienvenido, Enf\. Rosa Mamani/ })).toBeVisible()
    await expect(page.getByText('Cola de signos vitales y próximas citas')).toBeVisible()
    await expect(page.getByText('José Condori')).toBeVisible()
  })

  test('Personal clínico lista médicos/enfermería y descarga reporte PDF', async ({ page }) => {
    await mockAuth(page, adminUser)
    await page.route(`${API_BASE}/staff*`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [
            { id: 1, user_id: 2, full_name: 'Dr. Mateo Salazar', position: 'Médico', specialty: 'Medicina interna', status: 'active' },
            { id: 2, user_id: 3, full_name: 'Enf. Rosa Mamani', position: 'Enfermera', specialty: 'Enfermería comunitaria', status: 'active' },
          ],
          total: 2,
        }),
      })
    })

    await page.goto('/staff')
    await expect(page.getByRole('heading', { name: 'Personal clínico', exact: true })).toBeVisible()
    await expect(page.getByText('Dr. Mateo Salazar')).toBeVisible()
    await expect(page.getByText('Enf. Rosa Mamani')).toBeVisible()

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Descargar reporte' }).click(),
    ])
    expect(download.suggestedFilename()).toMatch(/^reporte-personal-clinico-\d{4}-\d{2}-\d{2}\.pdf$/)
  })

  test('Personal administrativo permite crear cuenta y descargar reporte PDF', async ({ page }) => {
    await mockAuth(page, adminUser)
    const users: Array<Record<string, unknown>> = [
      { id: 1, email: 'admin@lingaia.local', display_name: 'Administrador Local', status: 'active', roles: ['Administrator'], permissions: [] },
    ]
    await page.route(`${API_BASE}/users*`, async (route) => {
      if (route.request().method() === 'POST') {
        const body = route.request().postDataJSON() as { email: string; display_name: string; role: string }
        const created = { id: 9, email: body.email, display_name: body.display_name, status: 'active', roles: [body.role], permissions: [] }
        users.unshift(created)
        await route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(created) })
        return
      }
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: users, total: users.length }) })
    })

    await page.goto('/admin/users')
    await expect(page.getByRole('heading', { name: 'Personal administrativo' })).toBeVisible()
    await page.getByRole('button', { name: 'Crear administrativo' }).click()
    const dialog = page.getByRole('dialog', { name: 'Crear personal administrativo' })
    await dialog.getByLabel('Correo electrónico').fill('recepcion@lingaia.local')
    await dialog.getByLabel('Nombre visible').fill('Recepción Central')
    await dialog.getByLabel('Contraseña').fill('Recepcion123!')
    await dialog.getByRole('button', { name: 'Crear administrativo' }).click()

    await expect(dialog).toBeHidden()
    await expect(page.getByText('Recepción Central')).toBeVisible()

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Descargar reporte' }).click(),
    ])
    expect(download.suggestedFilename()).toMatch(/^reporte-personal-administrativo-\d{4}-\d{2}-\d{2}\.pdf$/)
  })

  test('Citas y Pacientes permiten descargar reportes PDF y Datasets no muestra botón de reporte', async ({ page }) => {
    await mockAuth(page, adminUser)
    await page.route(`${API_BASE}/appointments*`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: 50,
            patient_id: 1,
            patient_name: 'Lucía Huamán',
            physician_id: 2,
            physician_name: 'Dr. Mateo Salazar',
            nurse_id: 3,
            nurse_name: 'Enf. Rosa Mamani',
            starts_at: new Date().toISOString(),
            reason: 'Control general',
            status: 'scheduled',
            reschedule_reason: null,
            consultation_id: null,
            vital_sign_id: null,
          },
        ]),
      })
    })
    await page.route(`${API_BASE}/patients*`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [
            {
              id: 1,
              identity_type: 'DNI',
              identity_number: '12345678',
              first_name: 'Lucía',
              last_name: 'Huamán',
              birth_date: '1988-04-12',
              sex: 'Femenino',
              phone: null,
              origin: 'Cusco',
              maternal_language: 'Quechua',
              background: null,
              status: 'active',
            },
          ],
          total: 1,
        }),
      })
    })
    await page.route(`${API_BASE}/staff*`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: [], total: 0 }) })
    })
    await page.route(`${API_BASE}/datasets*`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ items: [] }) })
    })

    await page.goto('/appointments')
    const [apptDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Descargar reporte' }).click(),
    ])
    expect(apptDownload.suggestedFilename()).toMatch(/^reporte-citas-\d{4}-\d{2}-\d{2}\.pdf$/)

    await page.goto('/patients')
    const [patientDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Descargar reporte' }).click(),
    ])
    expect(patientDownload.suggestedFilename()).toMatch(/^reporte-pacientes-\d{4}-\d{2}-\d{2}\.pdf$/)

    await page.goto('/datasets')
    await expect(page.getByRole('heading', { name: 'Datasets' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Descargar reporte' })).toHaveCount(0)
  })

  test('Auditoría valida clave de visualización y muestra eventos enmascarados', async ({ page }) => {
    await mockAuth(page, adminUser)
    await page.route(`${API_BASE}/audit*`, async (route) => {
      const key = route.request().headers()['x-audit-view-key']
      if (key !== 'clave-auditoria') {
        await route.fulfill({ status: 403, contentType: 'application/json', body: JSON.stringify({ detail: 'Forbidden' }) })
        return
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [
            {
              id: 1,
              actor_id: 1,
              action: 'patient_created',
              resource: 'patient:***',
              result: 'success',
              occurred_at: '2026-12-05T02:00:00Z',
            },
          ],
          page: 1,
          page_size: 25,
          total: 1,
        }),
      })
    })

    await page.goto('/audit')
    await expect(page.getByRole('heading', { name: 'Bitácora de auditoría' })).toBeVisible()

    await page.getByLabel('Clave de visualización').fill('clave-incorrecta')
    await page.getByRole('button', { name: 'Ver bitácora' }).click()
    await expect(page.getByRole('alert')).toContainText('No tenés permiso')

    await page.getByLabel('Clave de visualización').fill('clave-auditoria')
    await page.getByRole('button', { name: 'Ver bitácora' }).click()
    await expect(page.getByText('patient_created')).toBeVisible()
    await expect(page.getByText('patient:***')).toBeVisible()
  })
})
