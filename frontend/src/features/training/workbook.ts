// Excel 2003 XML avoids a spreadsheet dependency and can be opened directly in Excel.
export const columns = ['id', 'source_language', 'source_text', 'target_language', 'target_text'] as const
export type TrainingRow = Record<typeof columns[number], string>
const namespace = 'urn:schemas-microsoft-com:office:spreadsheet'
const cells = (values: readonly string[]) => `<Row>${values.map((value) => `<Cell><Data ss:Type="String">${value}</Data></Cell>`).join('')}</Row>`
export const templateWorkbook = `<?xml version="1.0" encoding="UTF-8"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="${namespace}" xmlns:ss="${namespace}">
<Worksheet ss:Name="Traduccion"><Table>${cells(columns)}${cells(['Q001', 'quy', 'Umay nanawan.', 'es', 'Me duele la cabeza.'])}</Table></Worksheet>
</Workbook>`

export function downloadTemplate() {
  const url = URL.createObjectURL(new Blob([templateWorkbook], { type: 'application/vnd.ms-excel;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'plantilla-traduccion.xls'
  document.body.append(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export function parseWorkbook(content: string): TrainingRow[] {
  if (/<!DOCTYPE|<!ENTITY/i.test(content)) throw new Error('Usá la plantilla Excel sin contenido externo.')
  const xml = new DOMParser().parseFromString(content, 'application/xml')
  if (xml.querySelector('parsererror') || xml.documentElement.localName !== 'Workbook' || xml.documentElement.namespaceURI !== namespace) {
    throw new Error('Archivo inválido. Descargá y completá la plantilla Excel (.xls XML).')
  }
  const sheets = xml.getElementsByTagNameNS(namespace, 'Worksheet')
  if (sheets.length !== 1) throw new Error('La plantilla debe contener una sola hoja.')
  const rows = Array.from(sheets[0].getElementsByTagNameNS(namespace, 'Row'))
  if (rows.length < 2 || rows.length > 5001) throw new Error('El archivo debe contener entre 1 y 5.000 frases.')
  const values = rows.map((row) => {
    if (row.hasAttributeNS(namespace, 'Index')) throw new Error('No insertes filas vacías antes de la tabla de la plantilla.')
    const result = Array<string>(columns.length + 1).fill('')
    let index = 0
    for (const cell of Array.from(row.children)) {
      if (cell.localName !== 'Cell') continue
      const explicitIndex = cell.getAttributeNS(namespace, 'Index')
      if (explicitIndex) index = Number(explicitIndex) - 1
      if (!Number.isInteger(index) || index < 0 || index >= result.length || cell.hasAttributeNS(namespace, 'Formula') || cell.hasAttributeNS(namespace, 'MergeAcross')) {
        throw new Error('La plantilla no admite columnas adicionales, fórmulas ni celdas combinadas.')
      }
      result[index++] = cell.getElementsByTagNameNS(namespace, 'Data')[0]?.textContent?.trim() ?? ''
    }
    return result
  })
  const headers = values[0].slice(0, columns.length + (values[0][columns.length] ? 1 : 0))
  const hasAudioColumn = headers.length > columns.length && headers[columns.length] === 'audio_path'
  if (headers.slice(0, columns.length).join('|') !== columns.join('|') || (headers.length !== columns.length && !hasAudioColumn)) throw new Error(`Las columnas deben ser: ${columns.join(', ')}.`)
  const ids = new Map<string, string>()
  const key = (value: string) => value.normalize('NFKC').toLowerCase().replace(/[‘’]/g, "'").replace(/[^\p{L}\p{N}_\s']/gu, ' ').trim().replace(/\s+/g, ' ')
  return values.slice(1).map((row, index) => {
    if (row.slice(0, columns.length).some((value) => !value || value.length > 2000)) throw new Error(`Fila ${index + 2}: completá todas las columnas (máximo 2.000 caracteres por celda).`)
    if (row.some((value) => value.length > 2000)) throw new Error(`Fila ${index + 2}: máximo 2.000 caracteres por celda.`)
    if (row[1] !== 'quy' || row[3] !== 'es') throw new Error(`Fila ${index + 2}: usá quy como origen y es como destino.`)
    const pair = JSON.stringify([key(row[2]), key(row[4])])
    if (ids.has(row[0]) && ids.get(row[0]) !== pair) throw new Error(`Fila ${index + 2}: el ID ${row[0]} se usa para pares diferentes.`)
    ids.set(row[0], pair)
    return Object.fromEntries(columns.map((column, position) => [column, row[position]])) as TrainingRow
  })
}
