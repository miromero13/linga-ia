import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { TrainingPage } from './page'
import { parseWorkbook, templateWorkbook } from './workbook'
import { apiRequest } from '@/lib/api-client'
import { useAuthStore } from '@/stores/auth-store'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))
afterEach(() => { cleanup(); useAuthStore.getState().clearSession(); vi.resetAllMocks() })

it('allows exact duplicate rows for server cleanup but rejects a conflicting repeated ID', () => {
  const dataRow = templateWorkbook.match(/<Row><Cell><Data ss:Type="String">Q001[\s\S]*?<\/Row>/)![0]
  const duplicated = templateWorkbook.replace('</Table>', `${dataRow}</Table>`)
  expect(parseWorkbook(duplicated)).toHaveLength(2)
  const conflicting = templateWorkbook.replace('</Table>', `${dataRow.replace('Umay nanawan.', 'Otra frase.')}</Table>`)
  expect(() => parseWorkbook(conflicting)).toThrow(/ID/)
})

it('shows held-out comparison, exact counts and a clear non-activation result', async () => {
  const metric = (chrf: number) => ({ chrf, matched: 4, total: 19, exact_match: 4 / 19, examples: [{ id: 'Q071', source_text: "Q'ichaliywan kachkani.", expected: 'Tengo diarrea.', generated: 'Estoy enfermo.', chrf: 20 }] })
  vi.mocked(apiRequest).mockResolvedValue({ job: {
    id: 'new-protocol', status: 'completed', progress: 100, rows: 201, base_model: 'nllb', epoch: 15, loss: 0.02,
    quality: null, error: null, activated: false,
    evaluation: { version: 2, dataset: { received: 201, cleaned: 200, duplicates_removed: 1, groups: 140, train: 162, validation: 19, test: 19 },
      selected_epoch: 5, phase: 'completed', baseline: { validation: metric(40), test: metric(45) }, candidate: { validation: metric(50), test: metric(43) }, activation: { accepted: false, reason: 'No test improvement' } },
  }, active_model: { id: 'previous-model', base_model: 'nllb' } })
  useAuthStore.setState({ user: { id: 1, email: 'admin@example.com', display_name: 'Admin', status: 'active', roles: ['Administrator'], permissions: ['translations:use'] } })
  render(<TrainingPage />)
  expect(await screen.findByRole('region', { name: 'Evaluación automática' })).toBeInTheDocument()
  expect(screen.getByText('162 entrenamiento · 19 validación · 19 prueba')).toBeInTheDocument()
  expect(screen.getByText('Mejor época por validación: 5')).toBeInTheDocument()
  expect(screen.getByText(/Modelo no activado/)).toBeInTheDocument()
  expect(screen.getByText('Tengo diarrea.')).toBeInTheDocument()
  expect(screen.getByText("Q'ichaliywan kachkani.")).toBeInTheDocument()
  expect(screen.getByText(/1 duplicados eliminados/)).toBeInTheDocument()
  expect(screen.queryByText(/Pares reproducidos por el modelo/)).not.toBeInTheDocument()
})
