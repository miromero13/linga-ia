import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { TrainingPage } from './page'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
afterEach(() => { cleanup(); useAuthStore.getState().clearSession(); vi.resetAllMocks() })
const admin = { id: 1, email: 'admin@example.com', display_name: 'Admin', status: 'active', roles: ['Administrator'], permissions: ['translations:use'] }

it('shows actual failed generations instead of presenting finite loss as learned', async () => {
  vi.mocked(apiRequest).mockResolvedValue({ job: {
    id: 'failed-fit', status: 'failed', progress: 94, rows: 200, base_model: 'nllb', epoch: 30, loss: 0.01,
    error: 'The model did not learn all submitted pairs (199/200 generated matches).',
    quality: { total: 200, matched: 199, accuracy: 0.995, mismatches: [{ id: 'Q071', expected: 'Tengo diarrea.', generated: 'Estoy con mi herida.' }] },
  }, active_model: { id: 'previous-model', base_model: 'nllb' } })
  useAuthStore.setState({ user: admin })
  render(<TrainingPage />)
  expect(await screen.findByText('Pares reproducidos por el modelo: 199/200')).toBeInTheDocument()
  expect(screen.getByText('Tengo diarrea.')).toBeInTheDocument()
  expect(screen.getByText('Estoy con mi herida.')).toBeInTheDocument()
  expect(screen.getByText(/no evaluación independiente/)).toBeInTheDocument()
})

it('labels legacy completed jobs without generated-quality proof', async () => {
  vi.mocked(apiRequest).mockResolvedValue({ job: { id: 'legacy', status: 'completed', progress: 100, rows: 200, base_model: 'nllb', epoch: 3, loss: 1.46, error: null }, active_model: { id: 'legacy', base_model: 'nllb' } })
  useAuthStore.setState({ user: admin })
  render(<TrainingPage />)
  expect(await screen.findByText(/entrenamiento anterior no verificó/)).toBeInTheDocument()
})
