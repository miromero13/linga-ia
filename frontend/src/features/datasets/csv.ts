export type DatasetExample = { texto_origen: string; texto_espanol: string; audio_path: string }
export type ParsedDatasetCsv = { rows: DatasetExample[]; wordCount: number }
export const MAX_CSV_BYTES = 2 * 1024 * 1024
const limits = { texto_origen: 4000, texto_espanol: 4000, audio_path: 1000 }

function detectDelimiter(source: string): string {
  let quoted = false
  for (let index = 0; index < source.length; index += 1) {
    const char = source[index]
    if (char === '"') {
      if (quoted && source[index + 1] === '"') index += 1
      else quoted = !quoted
    } else if (!quoted && (char === ',' || char === ';')) return char
    else if (!quoted && (char === '\n' || char === '\r')) break
  }
  return ','
}

function records(source: string, delimiter: string): string[][] {
  const rows: string[][] = []
  let row: string[] = [], field = '', quoted = false, closed = false
  for (let index = 0; index < source.length; index += 1) {
    const char = source[index]
    if (quoted) {
      if (char === '"' && source[index + 1] === '"') { field += '"'; index += 1 }
      else if (char === '"') { quoted = false; closed = true }
      else field += char
      continue
    }
    if (closed && char !== delimiter && char !== '\r' && char !== '\n' && char.trim() !== '') throw new Error('El CSV contiene comillas mal formadas.')
    if (char === '"') {
      if (field.length || closed) throw new Error('El CSV contiene comillas mal formadas.')
      quoted = true
    } else if (char === delimiter) { row.push(field); field = ''; closed = false }
    else if (char === '\r' || char === '\n') {
      if (char === '\r' && source[index + 1] === '\n') index += 1
      row.push(field); rows.push(row); row = []; field = ''; closed = false
    } else { field += char; closed = false }
  }
  if (quoted) throw new Error('El CSV contiene comillas mal formadas.')
  if (field.length || row.length || closed) { row.push(field); rows.push(row) }
  return rows
}

export function parseDatasetCsv(input: string): ParsedDatasetCsv {
  const source = input.replace(/^\uFEFF/, '')
  if (new TextEncoder().encode(source).length > MAX_CSV_BYTES) throw new Error('El archivo CSV supera el límite de 2 MiB.')
  const parsed = records(source, detectDelimiter(source))
  const headers = (parsed.shift() ?? []).map((value) => value.trim())
  if (new Set(headers).size !== headers.length) throw new Error('El CSV contiene columnas duplicadas.')
  if (headers.some((header) => !['texto_origen', 'texto_espanol', 'audio_path'].includes(header))) throw new Error('El CSV contiene columnas no permitidas.')
  if (!headers.includes('texto_origen') || !headers.includes('texto_espanol')) throw new Error('El CSV debe incluir texto_origen y texto_espanol.')
  const rows: DatasetExample[] = []
  for (const fields of parsed) {
    const values = headers.map((_, index) => (fields[index] ?? '').trim())
    if (values.every((value) => !value)) continue
    if (fields.length !== headers.length) throw new Error('El CSV contiene filas con un número de campos incorrecto.')
    const record = Object.fromEntries(headers.map((header, index) => [header, values[index]]))
    const sourceText = record.texto_origen ?? '', spanish = record.texto_espanol ?? '', audio = record.audio_path ?? ''
    if (!sourceText || !spanish) throw new Error('Cada fila debe incluir texto_origen y texto_espanol.')
    if (sourceText.length > limits.texto_origen || spanish.length > limits.texto_espanol || audio.length > limits.audio_path) throw new Error('Una celda supera el límite permitido de caracteres.')
    rows.push({ texto_origen: sourceText, texto_espanol: spanish, audio_path: audio })
    if (rows.length > 5000) throw new Error('El CSV no puede superar 5000 filas.')
  }
  if (!rows.length) throw new Error('El CSV debe incluir al menos una fila con textos.')
  return { rows, wordCount: rows.reduce((total, row) => total + row.texto_origen.split(/\s+/).filter(Boolean).length, 0) }
}

export function templateCsv(): string { return '\uFEFFaudio_path,texto_origen,texto_espanol\r\n' }
