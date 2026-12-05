import { describe, expect, it } from 'vitest'
import { parseDatasetCsv, templateCsv } from './csv'

describe('dataset CSV contract', () => {
  it('parses BOM, semicolon delimiters, quoted commas and multiline fields', () => {
    expect(parseDatasetCsv('\uFEFFtexto_origen;texto_espanol;audio_path\n"Rimay, kay\nlla";"Hola; mundo";audios/uno.wav').rows).toEqual([
      { texto_origen: 'Rimay, kay\nlla', texto_espanol: 'Hola; mundo', audio_path: 'audios/uno.wav' },
    ])
  })
  it('rejects duplicate, unknown, missing and malformed columns and blank texts', () => {
    for (const csv of ['texto_origen,texto_origen,texto_espanol\na,b,c', 'texto_origen,texto_espanol,otra\na,b,c', 'texto_origen\na', 'texto_origen,texto_espanol\n"a,b', 'texto_origen,texto_espanol\n,b']) expect(() => parseDatasetCsv(csv)).toThrow()
  })
  it('rejects missing trailing fields but accepts explicit blank audio and omitted audio column', () => {
    expect(() => parseDatasetCsv('texto_origen,texto_espanol,audio_path\nsource,spanish')).toThrow()
    expect(parseDatasetCsv('texto_origen,texto_espanol,audio_path\n,,\nsource,spanish,').rows).toEqual([
      { texto_origen: 'source', texto_espanol: 'spanish', audio_path: '' },
    ])
    expect(parseDatasetCsv('texto_origen,texto_espanol\nsource,spanish').rows).toEqual([
      { texto_origen: 'source', texto_espanol: 'spanish', audio_path: '' },
    ])
  })
  it('ignores blank rows, counts source words and creates a BOM universal template', () => {
    expect(parseDatasetCsv('texto_origen,texto_espanol\n Kay pacha , Tierra\n , ').rows).toHaveLength(1)
    expect(parseDatasetCsv('texto_origen,texto_espanol\nKay pacha,Tierra').wordCount).toBe(2)
    expect(templateCsv()).toBe('\uFEFFaudio_path,texto_origen,texto_espanol\r\n')
  })
})
