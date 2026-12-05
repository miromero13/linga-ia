import { afterEach, describe, expect, it, vi } from 'vitest'
import { buildPdfReportBytes, downloadPdfReport } from './pdf-report'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function decodeLatin1(bytes: Uint8Array): string {
  let text = ''
  for (let i = 0; i < bytes.length; i += 1) {
    text += String.fromCharCode(bytes[i])
  }
  return text
}

describe('PDF report generator', () => {
  it('builds a valid PDF 1.4 document with KPIs, Spanish text, and table rows', () => {
    const bytes = buildPdfReportBytes({
      filenamePrefix: 'reporte-pacientes',
      title: 'Reporte de Pacientes',
      subtitle: 'Directorio de pacientes registrados',
      generatedBy: 'Admin Principal',
      filterSummary: 'Todos los pacientes registrados',
      kpis: [
        { label: 'Total pacientes', value: 2 },
        { label: 'Lengua Quechua', value: 2 },
      ],
      sections: [
        {
          title: 'Listado de pacientes',
          columns: [
            { header: 'Paciente', widthWeight: 2 },
            { header: 'Lengua', widthWeight: 1 },
          ],
          rows: [
            ['Lucía Huamán', 'Quechua'],
            ['José Condori (control)', 'Quechua'],
          ],
        },
      ],
    })

    const content = decodeLatin1(bytes)
    expect(content.startsWith('%PDF-1.4\n')).toBe(true)
    expect(content.trimEnd().endsWith('%%EOF')).toBe(true)
    expect(content).toContain('Reporte de Pacientes')
    expect(content).toContain('Quechua')
    expect(content).toContain('Jos\u00e9 Condori \\(control\\)')
    expect(content).toContain('P\u00e1gina 1 de 1')
  })

  it('paginates automatically across multiple pages when rows overflow a page', () => {
    const rows = Array.from({ length: 45 }, (_, idx) => [`Paciente ${idx + 1}`, 'Quechua'])
    const bytes = buildPdfReportBytes({
      filenamePrefix: 'reporte-largo',
      title: 'Reporte Extenso',
      sections: [
        {
          title: 'Registros',
          columns: [
            { header: 'Paciente', widthWeight: 2 },
            { header: 'Lengua', widthWeight: 1 },
          ],
          rows,
        },
      ],
    })

    const content = decodeLatin1(bytes)
    expect(content).toContain('/Count 2')
    expect(content).toContain('P\u00e1gina 1 de 2')
    expect(content).toContain('P\u00e1gina 2 de 2')
  })

  it('creates an application/pdf Blob and triggers a .pdf file download', () => {
    const createObjectURL = vi.fn((_obj: Blob | MediaSource) => 'blob:pdf-report')
    const revokeObjectURL = vi.fn()
    vi.stubGlobal('URL', { ...URL, createObjectURL, revokeObjectURL })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)

    const filename = downloadPdfReport({
      filenamePrefix: 'reporte-personal-clinico',
      title: 'Reporte de Personal Clínico',
      sections: [{ title: 'Personal', columns: [{ header: 'Nombre' }], rows: [['Dr. Mateo Salazar']] }],
    })

    expect(filename).toMatch(/^reporte-personal-clinico-\d{4}-\d{2}-\d{2}\.pdf$/)
    expect(createObjectURL).toHaveBeenCalledOnce()
    const blobArg = createObjectURL.mock.calls[0]?.[0] as Blob
    expect(blobArg).toBeInstanceOf(Blob)
    expect(blobArg.type).toBe('application/pdf')
    expect(blobArg.size).toBeGreaterThan(200)
    expect(clickSpy).toHaveBeenCalledOnce()
  })
})
