import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { AsrTrainingPage } from './page'
import { templateWorkbook } from './workbook'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
const admin = { id: 1, email: 'admin@example.com', display_name: 'Admin', status: 'active', roles: ['Administrator'], permissions: [] }
const empty = { job: null, active_model: null }
const job = { id: 'asr-job', status: 'queued', progress: 0, epoch: 0, loss: null, base_model: 'whisper', rows: 3, error: null, evaluation: null, activated: null, activation_reason: null }
beforeEach(() => { vi.mocked(apiRequest).mockResolvedValue(empty) })
afterEach(() => { cleanup(); useAuthStore.getState().clearSession(); vi.resetAllMocks() })
function openPage() { useAuthStore.setState({ user: admin }); render(<AsrTrainingPage />) }
async function selectFiles() {
  const data = templateWorkbook.match(/<Row><Cell><Data ss:Type="String">Q001[\s\S]*?<\/Row>/)![0]
  const content = templateWorkbook.replace('</Table>', `${data.replaceAll('Q001', 'Q002')}${data.replaceAll('Q001', 'Q003')}</Table>`)
  const excel = new File([content], 'grabaciones.xls')
  Object.defineProperty(excel, 'text', { value: async () => content })
  fireEvent.change(screen.getByLabelText('Archivo Excel'), { target: { files: [excel] } })
  await screen.findByText(/3 filas listas/)
  const zip = new File(['test-body'], 'audios.zip')
  fireEvent.change(screen.getByLabelText('Archivo ZIP'), { target: { files: [zip] } })
  await waitFor(() => expect(screen.getByRole('button', { name: 'Iniciar entrenamiento' })).toBeEnabled())
  return zip
}

it('uploads text manifest then raw ZIP then starts a real job, without double submission', async () => {
  let started = false
  vi.mocked(apiRequest).mockImplementation(async (path) => {
    if (path === '/asr-training/datasets') return { id: 'dataset-one', rows: 3, ready: false } as never
    if (path.endsWith('/audio')) return { id: 'dataset-one', rows: 3, ready: true } as never
    if (path === '/asr-training/jobs') { started = true; return job as never }
    return (started ? { job: { ...job, status: 'completed', progress: 100, activated: true }, active_model: { id: 'asr-job', base_model: 'whisper' } } : empty) as never
  })
  openPage()
  const zip = await selectFiles()
  const button = screen.getByRole('button', { name: 'Iniciar entrenamiento' })
  fireEvent.click(button)
  fireEvent.click(button)
  expect(await screen.findByText('Modelo nuevo activado')).toBeInTheDocument()
  const mutations = vi.mocked(apiRequest).mock.calls.filter(([, init]) => init?.method)
  expect(mutations.map(([path]) => path)).toEqual(['/asr-training/datasets', '/asr-training/datasets/dataset-one/audio', '/asr-training/jobs'])
  expect(mutations[1][1]).toEqual({ method: 'PUT', body: zip, headers: { 'Content-Type': 'application/zip' } })
  expect(JSON.parse(String(mutations[0][1]?.body)).rows).toHaveLength(3)
  expect(JSON.parse(String(mutations[2][1]?.body))).toEqual({ dataset_id: 'dataset-one' })
})

it('does not start or automatically retry training when ZIP validation fails', async () => {
  vi.mocked(apiRequest).mockImplementation(async (path) => {
    if (path === '/asr-training/datasets') return { id: 'dataset-one' } as never
    if (path.endsWith('/audio')) throw new Error('El ZIP no contiene los WAV requeridos')
    return empty as never
  })
  openPage()
  await selectFiles()
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar entrenamiento' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('El ZIP no contiene los WAV requeridos')
  expect(vi.mocked(apiRequest).mock.calls.some(([path]) => path === '/asr-training/jobs')).toBe(false)
  expect(vi.mocked(apiRequest).mock.calls.filter(([path]) => path.endsWith('/audio'))).toHaveLength(1)
})

it('retries initial status inspection and transcribes raw WAV with server model identity', async () => {
  vi.mocked(apiRequest).mockRejectedValueOnce(new Error('Servidor no disponible')).mockResolvedValue(empty)
  openPage()
  expect(await screen.findByRole('alert')).toHaveTextContent('Servidor no disponible')
  fireEvent.click(screen.getByRole('button', { name: 'Actualizar estado' }))
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  fireEvent.click(screen.getByRole('tab', { name: 'Probador' }))
  const wav = new File(['audio'], 'voz.wav')
  fireEvent.change(screen.getByLabelText('Grabación WAV'), { target: { files: [wav] } })
  vi.mocked(apiRequest).mockResolvedValueOnce({ text: 'Umay nanawan.', model_id: 'active-whisper', trained: true })
  fireEvent.click(screen.getByRole('button', { name: 'Transcribir' }))
  expect(await screen.findByText('Umay nanawan.')).toBeInTheDocument()
  expect(screen.getByText(/active-whisper/)).toBeInTheDocument()
  expect(apiRequest).toHaveBeenCalledWith('/asr-training/test', { method: 'POST', body: wav, headers: { 'Content-Type': 'audio/wav' } })
})

it('denies non-administrators before any API call', () => {
  useAuthStore.setState({ user: { ...admin, roles: ['Physician'] } })
  render(<AsrTrainingPage />)
  expect(screen.getByText('Acceso denegado')).toBeInTheDocument()
  expect(apiRequest).not.toHaveBeenCalled()
})
