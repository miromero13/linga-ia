import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { TrainingPage } from './page'
import { parseWorkbook, templateWorkbook } from './workbook'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
const job = (id: string, status: string) => ({ id, status, progress: status === 'completed' ? 100 : 20, rows: 1, base_model: 'base', error: status === 'failed' ? 'Training failed' : null, loss: 0.3, epoch: 1 })
const admin = { id: 1, email: 'a@example.com', display_name: 'Admin', status: 'active', roles: ['Administrator'], permissions: ['translations:use'] }
afterEach(() => { cleanup(); useAuthStore.getState().clearSession(); vi.resetAllMocks() })
const open = () => { useAuthStore.setState({ user: admin }); render(<TrainingPage />) }
async function upload(content = templateWorkbook) {
  const file = new File([content], 'phrases.xls')
  Object.defineProperty(file, 'text', { value: async () => content })
  fireEvent.change(screen.getByLabelText('Archivo Excel'), { target: { files: [file] } })
  await screen.findByText('1 frases listas para revisar.')
}

it('supports optional blank audio metadata without requiring it or reading a file', () => {
  const xml = templateWorkbook.replace('target_text</Data></Cell>', 'target_text</Data></Cell><Cell><Data ss:Type="String">audio_path</Data></Cell>')
  expect(parseWorkbook(xml)[0].source_text).toBe('Umay nanawan.')
  expect(parseWorkbook(templateWorkbook)).toHaveLength(1)
})

it('recovers status inspection errors with an explicit retry', async () => {
  vi.mocked(apiRequest).mockRejectedValueOnce(new Error('Servidor no disponible')).mockResolvedValue({ job: null, active_model: null })
  open()
  expect(await screen.findByRole('alert')).toHaveTextContent('Servidor no disponible')
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar estado' }))
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
})

it('starts text-only, activates completed model and sends only new rows on rerun', async () => {
  let current: ReturnType<typeof job> | null = null
  let active: { id: string; base_model: string } | null = null
  const payloads: string[] = []
  vi.mocked(apiRequest).mockImplementation(async (_path, init) => {
    if (init?.method === 'POST') {
      payloads.push(String(init.body))
      current = job(`run-${payloads.length}`, 'queued')
      return current as never
    }
    if (current) { current = job(current.id, 'completed'); active = { id: current.id, base_model: 'base' } }
    return { job: current, active_model: active } as never
  })
  open()
  await upload()
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar entrenamiento' }))
  expect(await screen.findByText(/Entrenamiento completado/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('tab', { name: 'Probador' }))
  expect(await screen.findByText(/Modelo activo: run-1/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('tab', { name: 'Entrenamiento' }))
  await upload(templateWorkbook.replace('Q001', 'Q002').replace('Umay nanawan.', 'Otra frase.'))
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar entrenamiento' }))
  await waitFor(() => expect(payloads).toHaveLength(2))
  const first = JSON.parse(payloads[0]); const second = JSON.parse(payloads[1])
  expect(first.rows).toHaveLength(1)
  expect(second.rows).toHaveLength(1)
  expect(second.rows[0].id).toBe('Q002')
  expect(payloads[1]).not.toContain('Umay nanawan.')
  expect(payloads[0]).not.toContain('audio')
})

it('preserves previous active model after training failure and keeps text rows for retry', async () => {
  let started = false
  vi.mocked(apiRequest).mockImplementation(async (_path, init) => {
    if (init?.method === 'POST') { started = true; return job('failed-run', 'queued') as never }
    return { job: started ? job('failed-run', 'failed') : null, active_model: { id: 'working-model', base_model: 'base' } } as never
  })
  open()
  await upload()
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar entrenamiento' }))
  expect(await screen.findByText(/Training failed/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Iniciar entrenamiento' })).toBeEnabled()
  fireEvent.click(screen.getByRole('tab', { name: 'Probador' }))
  expect(await screen.findByText(/Modelo activo: working-model/)).toBeInTheDocument()
})
