import { describe, expect, it } from 'vitest'
import { parseAsrWorkbook, templateWorkbook } from './workbook'

describe('ASR workbook', () => {
  it('provides a real one-speaker example and defaults a blank speaker', () => {
    const rows = parseAsrWorkbook(templateWorkbook)
    expect(rows).toEqual([{ id: 'Q001', audio_path: 'audio/Q001.wav', texto_quechua: 'Umay nanawan.', speaker_id: 'speaker_01' }])
  })
  it('accepts omitted speaker column and sparse blank speaker cells', () => {
    const withoutSpeaker = templateWorkbook.replace('<Cell><Data ss:Type="String">speaker_id</Data></Cell>', '').replace('<Cell><Data ss:Type="String">speaker_01</Data></Cell>', '')
    expect(parseAsrWorkbook(withoutSpeaker)[0].speaker_id).toBe('speaker_01')
  })
  it('rejects formula and traversal paths', () => {
    expect(() => parseAsrWorkbook(templateWorkbook.replace('audio/Q001.wav', '../Q001.wav'))).toThrow()
    expect(() => parseAsrWorkbook(templateWorkbook.replace('Umay nanawan.', ''))).toThrow()
    expect(() => parseAsrWorkbook(templateWorkbook.replace('<Cell>', '<Cell ss:Formula="=1">'))).toThrow()
    expect(() => parseAsrWorkbook(templateWorkbook.replace('audio/Q001.wav', 'audio\\\\Q001.wav'))).toThrow()
  })
})
