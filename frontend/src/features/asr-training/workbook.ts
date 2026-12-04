export const columns = ['id', 'audio_path', 'texto_quechua', 'speaker_id'] as const
export type AsrRow = { id: string; audio_path: string; texto_quechua: string; speaker_id: string }
const ns = 'urn:schemas-microsoft-com:office:spreadsheet'
const escapeXml = (value: string) => value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
const row = (cells: readonly string[]) => `<Row>${cells.map(value => `<Cell><Data ss:Type="String">${escapeXml(value)}</Data></Cell>`).join('')}</Row>`
export const templateWorkbook = `<?xml version="1.0" encoding="UTF-8"?>\n<?mso-application progid="Excel.Sheet"?>\n<Workbook xmlns="${ns}" xmlns:ss="${ns}"><Worksheet ss:Name="ASR"><Table>${row(columns)}${row(['Q001', 'audio/Q001.wav', 'Umay nanawan.', 'speaker_01'])}</Table></Worksheet></Workbook>`

export function downloadTemplate() {
  const url = URL.createObjectURL(new Blob([templateWorkbook], { type: 'application/vnd.ms-excel;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'plantilla-asr.xls'
  document.body.append(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export function parseAsrWorkbook(content: string): AsrRow[] {
  if (content.length > 2 * 1024 * 1024 || /<!DOCTYPE|<!ENTITY/i.test(content)) throw new Error('El Excel excede 2 MiB o contiene declaraciones externas.')
  const xml = new DOMParser().parseFromString(content, 'application/xml')
  if (xml.querySelector('parsererror') || xml.documentElement.localName !== 'Workbook' || xml.documentElement.namespaceURI !== ns) throw new Error('Archivo inválido. Usá la plantilla Excel 2003 XML.')
  const sheets = xml.getElementsByTagNameNS(ns, 'Worksheet')
  if (sheets.length !== 1) throw new Error('El Excel debe tener una sola hoja.')
  const rows = Array.from(sheets[0].getElementsByTagNameNS(ns, 'Row'))
  if (rows.length < 2 || rows.length > 1001) throw new Error('El archivo debe tener entre 1 y 1.000 grabaciones.')
  const data = rows.map(element => {
    if (element.hasAttributeNS(ns, 'Index')) throw new Error('No insertes filas vacías antes de la tabla.')
    const values = Array<string>(4).fill('')
    let index = 0
    for (const cell of Array.from(element.children).filter(child => child.localName === 'Cell')) {
      const explicit = cell.getAttributeNS(ns, 'Index')
      const next = explicit ? Number(explicit) - 1 : index
      if (!Number.isInteger(next) || next < index || next > 3 || cell.hasAttributeNS(ns, 'Formula') || cell.hasAttributeNS(ns, 'MergeAcross')) throw new Error('No se permiten fórmulas, columnas extra ni celdas combinadas.')
      values[next] = cell.getElementsByTagNameNS(ns, 'Data')[0]?.textContent?.trim() ?? ''
      index = next + 1
    }
    return values
  })
  if (data[0].slice(0, 3).join('|') !== columns.slice(0, 3).join('|') || (data[0][3] && data[0][3] !== 'speaker_id')) throw new Error(`Las columnas deben ser: ${columns.join(', ')}; speaker_id es opcional.`)
  const ids = new Set<string>()
  return data.slice(1).map((cells, index) => {
    const [id, audio_path, texto_quechua, speaker] = cells
    const speaker_id = speaker || 'speaker_01'
    if (!id || id.length > 100 || !texto_quechua || texto_quechua.length > 2000 || speaker_id.length > 100 || (!data[0][3] && speaker)) throw new Error(`Fila ${index + 2}: revisá ID, transcripción y speaker_id.`)
    if (ids.has(id)) throw new Error(`Fila ${index + 2}: ID duplicado ${id}.`)
    if (!audio_path || audio_path.length > 512 || !audio_path.toLowerCase().endsWith('.wav') || audio_path.includes('\\') || audio_path.includes('\0') || audio_path.startsWith('/') || /^[a-z][a-z0-9+.-]*:/i.test(audio_path) || audio_path.split('/').some(part => !part || part === '.' || part === '..')) throw new Error(`Fila ${index + 2}: audio_path debe ser una ruta relativa segura de un WAV.`)
    ids.add(id)
    return { id, audio_path, texto_quechua, speaker_id }
  })
}
