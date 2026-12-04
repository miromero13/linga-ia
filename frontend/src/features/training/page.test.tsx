import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { TrainingPage } from './page'
import { parseWorkbook, templateWorkbook } from './workbook'
import { useAuthStore } from '@/stores/auth-store'
import { translateText } from '@/features/transcription/api'
import { apiRequest } from '@/lib/api-client'

vi.mock('@/features/transcription/api', () => ({ translateText: vi.fn() }))
vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
const admin = { id: 1, email: 'admin@example.com', display_name: 'Admin', status: 'active', roles: ['Administrator'], permissions: ['translations:use'] }
beforeEach(() => { vi.mocked(apiRequest).mockResolvedValue({ job: null, active_model: null }) })
afterEach(() => { cleanup(); useAuthStore.getState().clearSession(); vi.restoreAllMocks(); vi.clearAllMocks() })
function openPage() { useAuthStore.setState({ user: admin }); render(<TrainingPage />) }

it('provides two tabs and the connected training action', () => {
  openPage()
  expect(screen.getByRole('tab', { name: 'Entrenamiento' })).toBeInTheDocument()
  expect(screen.getByRole('tab', { name: 'Probador' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: /Descargar plantilla Excel/ })).toBeEnabled()
  expect(screen.getByRole('button', { name: 'Iniciar entrenamiento' })).toBeDisabled()
})

it('downloads a real Excel XML template', () => {
  const create = vi.fn().mockReturnValue('blob:template')
  const revoke = vi.fn()
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: create })
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: revoke })
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  openPage()
  fireEvent.click(screen.getByRole('button', { name: /Descargar plantilla Excel/ }))
  expect(create).toHaveBeenCalledWith(expect.any(Blob))
  expect(click).toHaveBeenCalledOnce()
  expect(revoke).toHaveBeenCalledWith('blob:template')
})

it('reads its Excel template and rejects incomplete rows, unsupported directions and non-XML files', () => {
  expect(parseWorkbook(templateWorkbook)).toEqual([{ id: 'Q001', source_language: 'quy', source_text: 'Umay nanawan.', target_language: 'es', target_text: 'Me duele la cabeza.' }])
  expect(() => parseWorkbook(templateWorkbook.replace('Umay nanawan.', ''))).toThrow(/Fila 2/)
  expect(() => parseWorkbook(templateWorkbook.replace('>quy<', '>en<'))).toThrow(/quy/)
  expect(() => parseWorkbook('invalid')).toThrow(/plantilla/)
  expect(() => parseWorkbook(templateWorkbook.replace('<Row>', '<Row ss:Index="5">'))).toThrow()
})

it('previews a selected workbook and clears it when the next file is invalid', async () => {
  openPage()
  const file = new File([templateWorkbook], 'frases.xls')
  Object.defineProperty(file, 'text', { value: async () => templateWorkbook })
  fireEvent.change(screen.getByLabelText('Archivo Excel'), { target: { files: [file] } })
  expect(await screen.findByText('1 frases listas para revisar.')).toBeInTheDocument()
  expect(screen.getByText('Umay nanawan.')).toBeInTheDocument()
  vi.mocked(apiRequest).mockResolvedValueOnce({ id: 'j1', status: 'queued', progress: 0, rows: 1, base_model: 'base-v1', error: null, loss: null, epoch: null })
  fireEvent.click(screen.getByRole('button', { name: 'Iniciar entrenamiento' }))
  await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translations/training', expect.objectContaining({ method: 'POST', body: expect.stringContaining('Umay nanawan.') })))
  fireEvent.change(screen.getByLabelText('Archivo Excel'), { target: { files: [new File(['bad'], 'bad.xlsx')] } })
  expect(await screen.findByRole('alert')).toHaveTextContent(/\.xls/)
  expect(screen.queryByText('Umay nanawan.')).not.toBeInTheDocument()
})

it('tests the current model without claiming it has been trained and reports errors', async () => {
  vi.mocked(translateText).mockResolvedValueOnce({ sourceLanguage: 'quy', sourceText: 'Umay nanawan.', translatedText: 'Me duele la cabeza.', targetLanguage: 'es', modelMetadata: {} })
  vi.mocked(apiRequest).mockResolvedValue({ job: null, active_model: { id: 'trained-7', base_model: 'base-v1' } })
  openPage()
  fireEvent.click(screen.getByRole('tab', { name: 'Probador' }))
  expect(await screen.findByText(/trained-7/)).toBeInTheDocument()
  fireEvent.change(screen.getByLabelText('Texto en quechua'), { target: { value: 'Umay nanawan.' } })
  fireEvent.click(screen.getByRole('button', { name: 'Traducir' }))
  expect(await screen.findByText('Me duele la cabeza.')).toBeInTheDocument()
  expect(translateText).toHaveBeenCalledWith('Umay nanawan.', 'quy')
  vi.mocked(translateText).mockRejectedValueOnce(new Error('Servicio no disponible'))
  fireEvent.click(screen.getByRole('button', { name: 'Traducir' }))
  await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Servicio no disponible'))
  expect(screen.queryByText('Me duele la cabeza.')).not.toBeInTheDocument()
})

it('denies non-administrators', () => {
  useAuthStore.setState({ user: { ...admin, roles: ['Physician'] } })
  render(<TrainingPage />)
  expect(screen.getByText('Acceso denegado')).toBeInTheDocument()
  expect(screen.queryByRole('tab')).not.toBeInTheDocument()
})
