/**
 * Pure-TypeScript PDF 1.4 generator for LingaIA management reports.
 * Produces real, multi-page vector PDF documents with WinAnsi Spanish support
 * and zero external dependencies.
 */

export type PdfKpi = {
  label: string
  value: string | number
}

export type PdfTableColumn = {
  header: string
  widthWeight?: number
  align?: 'left' | 'right'
}

export type PdfTableSection = {
  title: string
  columns: PdfTableColumn[]
  rows: string[][]
  emptyMessage?: string
}

export type PdfReportSpec = {
  filenamePrefix: string
  title: string
  subtitle?: string
  generatedBy?: string
  filterSummary?: string
  kpis?: PdfKpi[]
  sections: PdfTableSection[]
}

const PAGE_WIDTH = 595.28
const PAGE_HEIGHT = 841.89
const MARGIN_X = 40
const CONTENT_WIDTH = PAGE_WIDTH - MARGIN_X * 2
const TOP_Y = PAGE_HEIGHT - 40
const FOOTER_Y = 32
const BOTTOM_LIMIT = 60

const PRIMARY: [number, number, number] = [0.06, 0.31, 0.32]
const PRIMARY_LIGHT: [number, number, number] = [0.93, 0.96, 0.96]
const ACCENT: [number, number, number] = [0.11, 0.49, 0.47]
const MUTED: [number, number, number] = [0.40, 0.45, 0.50]
const BORDER: [number, number, number] = [0.84, 0.87, 0.90]
const ROW_ALT: [number, number, number] = [0.97, 0.98, 0.99]
const WHITE: [number, number, number] = [1, 1, 1]
const TEXT_DARK: [number, number, number] = [0.10, 0.14, 0.18]

const WIN_ANSI_EXTRA: Record<number, number> = {
  0x20ac: 0x80, // €
  0x201a: 0x82, // ‚
  0x201e: 0x84, // „
  0x2026: 0x85, // …
  0x2018: 0x91, // ‘
  0x2019: 0x92, // ’
  0x201c: 0x93, // “
  0x201d: 0x94, // ”
  0x2022: 0x95, // •
  0x2013: 0x96, // –
  0x2014: 0x97, // —
}

function encodeWinAnsiPdfString(input: string): Uint8Array {
  const cleaned = input.replace(/[\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim()
  const bytes: number[] = []
  for (let i = 0; i < cleaned.length; i += 1) {
    const code = cleaned.charCodeAt(i)
    let byte: number
    if (code >= 0x20 && code <= 0x7e) {
      byte = code
    } else if (code >= 0xa0 && code <= 0xff) {
      byte = code
    } else if (WIN_ANSI_EXTRA[code] !== undefined) {
      byte = WIN_ANSI_EXTRA[code]
    } else {
      byte = 0x3f // '?'
    }
    if (byte === 0x28 || byte === 0x29 || byte === 0x5c) {
      bytes.push(0x5c)
    }
    bytes.push(byte)
  }
  return new Uint8Array(bytes)
}

function asciiBytes(text: string): Uint8Array {
  const out = new Uint8Array(text.length)
  for (let i = 0; i < text.length; i += 1) {
    out[i] = text.charCodeAt(i) & 0x7f
  }
  return out
}

function concatBytes(chunks: Uint8Array[]): Uint8Array {
  const total = chunks.reduce((sum, chunk) => sum + chunk.length, 0)
  const out = new Uint8Array(total)
  let offset = 0
  for (const chunk of chunks) {
    out.set(chunk, offset)
    offset += chunk.length
  }
  return out
}

function rgb(color: [number, number, number]): string {
  return `${color[0].toFixed(3)} ${color[1].toFixed(3)} ${color[2].toFixed(3)}`
}

function truncate(text: string, maxChars: number): string {
  const cleaned = text.replace(/\s+/g, ' ').trim()
  if (cleaned.length <= maxChars) return cleaned
  return `${cleaned.slice(0, Math.max(1, maxChars - 1)).trimEnd()}...`
}

function formatNow(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(now.getDate())}/${pad(now.getMonth() + 1)}/${now.getFullYear()} ${pad(now.getHours())}:${pad(now.getMinutes())}`
}

function formatDateStamp(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

class PdfCanvas {
  pages: Uint8Array[][] = []
  cursorY = TOP_Y

  constructor() {
    this.newPage()
  }

  newPage() {
    this.pages.push([])
    this.cursorY = TOP_Y
  }

  emit(chunk: Uint8Array | string) {
    this.pages[this.pages.length - 1].push(typeof chunk === 'string' ? asciiBytes(chunk) : chunk)
  }

  ensureSpace(neededHeight: number, onNewPage?: () => void) {
    if (this.cursorY - neededHeight < BOTTOM_LIMIT) {
      this.newPage()
      onNewPage?.()
    }
  }

  rect(
    x: number,
    yBottom: number,
    width: number,
    height: number,
    options: { fill?: [number, number, number]; stroke?: [number, number, number]; lineWidth?: number },
  ) {
    const parts = ['q']
    if (options.fill) parts.push(`${rgb(options.fill)} rg`)
    if (options.stroke) {
      parts.push(`${rgb(options.stroke)} RG`)
      parts.push(`${(options.lineWidth ?? 0.7).toFixed(2)} w`)
    }
    const op = options.fill && options.stroke ? 'B' : options.fill ? 'f' : 'S'
    parts.push(`${x.toFixed(2)} ${yBottom.toFixed(2)} ${width.toFixed(2)} ${height.toFixed(2)} re ${op} Q\n`)
    this.emit(parts.join(' '))
  }

  line(x1: number, y1: number, x2: number, y2: number, color = BORDER, lineWidth = 0.7) {
    this.emit(
      `q ${rgb(color)} RG ${lineWidth.toFixed(2)} w ${x1.toFixed(2)} ${y1.toFixed(2)} m ${x2.toFixed(2)} ${y2.toFixed(2)} l S Q\n`,
    )
  }

  text(
    x: number,
    y: number,
    content: string,
    options: { size?: number; bold?: boolean; color?: [number, number, number] } = {},
  ) {
    const size = options.size ?? 9.5
    const font = options.bold ? '/F2' : '/F1'
    const color = options.color ?? TEXT_DARK
    this.emit(
      concatBytes([
        asciiBytes(`q ${rgb(color)} rg BT ${font} ${size.toFixed(2)} Tf 1 0 0 1 ${x.toFixed(2)} ${y.toFixed(2)} Tm (`),
        encodeWinAnsiPdfString(content),
        asciiBytes(') Tj ET Q\n'),
      ]),
    )
  }

  textRight(
    rightX: number,
    y: number,
    content: string,
    options: { size?: number; bold?: boolean; color?: [number, number, number] } = {},
  ) {
    const size = options.size ?? 9.5
    const approxWidth = content.length * size * (options.bold ? 0.54 : 0.50)
    this.text(Math.max(MARGIN_X, rightX - approxWidth), y, content, options)
  }

  finalize(): Uint8Array {
    const totalPages = this.pages.length
    for (let i = 0; i < totalPages; i += 1) {
      const pageNum = i + 1
      const pageCmds = this.pages[i]
      pageCmds.push(
        asciiBytes(
          `q ${rgb(BORDER)} RG 0.60 w ${MARGIN_X.toFixed(2)} ${(FOOTER_Y + 12).toFixed(2)} m ${(PAGE_WIDTH - MARGIN_X).toFixed(2)} ${(FOOTER_Y + 12).toFixed(2)} l S Q\n`,
        ),
      )
      pageCmds.push(
        concatBytes([
          asciiBytes(`q ${rgb(MUTED)} rg BT /F1 8.00 Tf 1 0 0 1 ${MARGIN_X.toFixed(2)} ${FOOTER_Y.toFixed(2)} Tm (`),
          encodeWinAnsiPdfString('LingaIA · Reporte generado automáticamente · Uso interno'),
          asciiBytes(') Tj ET Q\n'),
        ]),
      )
      const label = `Página ${pageNum} de ${totalPages}`
      const approxW = label.length * 8 * 0.5
      pageCmds.push(
        concatBytes([
          asciiBytes(
            `q ${rgb(MUTED)} rg BT /F1 8.00 Tf 1 0 0 1 ${(PAGE_WIDTH - MARGIN_X - approxW).toFixed(2)} ${FOOTER_Y.toFixed(2)} Tm (`,
          ),
          encodeWinAnsiPdfString(label),
          asciiBytes(') Tj ET Q\n'),
        ]),
      )
    }

    const objects: Uint8Array[] = []
    const pageIds: number[] = []
    for (let i = 0; i < totalPages; i += 1) pageIds.push(5 + i * 2)

    objects.push(asciiBytes('<< /Type /Catalog /Pages 2 0 R >>'))
    objects.push(asciiBytes(`<< /Type /Pages /Kids [ ${pageIds.map((id) => `${id} 0 R`).join(' ')} ] /Count ${totalPages} >>`))
    objects.push(asciiBytes('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'))
    objects.push(asciiBytes('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'))

    for (let i = 0; i < totalPages; i += 1) {
      const contentId = 5 + i * 2 + 1
      const streamBytes = concatBytes(this.pages[i])
      objects.push(
        asciiBytes(
          `<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 ${PAGE_WIDTH.toFixed(2)} ${PAGE_HEIGHT.toFixed(2)} ] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${contentId} 0 R >>`,
        ),
      )
      objects.push(
        concatBytes([
          asciiBytes(`<< /Length ${streamBytes.length} >>\nstream\n`),
          streamBytes,
          asciiBytes('\nendstream'),
        ]),
      )
    }

    const header = new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d, 0x31, 0x2e, 0x34, 0x0a, 0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a])
    const parts: Uint8Array[] = [header]
    let currentOffset = header.length
    const offsets: number[] = [0]

    for (let i = 0; i < objects.length; i += 1) {
      offsets.push(currentOffset)
      const objHeader = asciiBytes(`${i + 1} 0 obj\n`)
      const objFooter = asciiBytes('\nendobj\n')
      parts.push(objHeader, objects[i], objFooter)
      currentOffset += objHeader.length + objects[i].length + objFooter.length
    }

    const xrefOffset = currentOffset
    let xref = `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`
    for (let i = 1; i < offsets.length; i += 1) {
      xref += `${String(offsets[i]).padStart(10, '0')} 00000 n \n`
    }
    xref += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`
    parts.push(asciiBytes(xref))

    return concatBytes(parts)
  }
}

export function buildPdfReportBytes(spec: PdfReportSpec): Uint8Array {
  const canvas = new PdfCanvas()

  const drawContinuationHeader = () => {
    canvas.text(MARGIN_X, TOP_Y - 4, `LINGAIA · ${truncate(spec.title, 65)} (continuación)`, {
      size: 9,
      bold: true,
      color: PRIMARY,
    })
    canvas.line(MARGIN_X, TOP_Y - 12, PAGE_WIDTH - MARGIN_X, TOP_Y - 12)
    canvas.cursorY = TOP_Y - 26
  }

  // Banner
  const bannerH = 66
  const bannerBottom = canvas.cursorY - bannerH
  canvas.rect(MARGIN_X, bannerBottom, CONTENT_WIDTH, bannerH, { fill: PRIMARY })
  canvas.text(MARGIN_X + 14, bannerBottom + 45, 'LINGAIA · FUNDACIÓN', {
    size: 8.5,
    bold: true,
    color: [0.76, 0.90, 0.89],
  })
  canvas.text(MARGIN_X + 14, bannerBottom + 24, truncate(spec.title, 54), {
    size: 15,
    bold: true,
    color: WHITE,
  })
  if (spec.subtitle) {
    canvas.text(MARGIN_X + 14, bannerBottom + 10, truncate(spec.subtitle, 72), {
      size: 8.5,
      color: [0.86, 0.93, 0.93],
    })
  }
  canvas.textRight(PAGE_WIDTH - MARGIN_X - 14, bannerBottom + 42, `Emitido: ${formatNow()}`, {
    size: 8.5,
    color: WHITE,
  })
  if (spec.generatedBy) {
    canvas.textRight(PAGE_WIDTH - MARGIN_X - 14, bannerBottom + 26, `Usuario: ${truncate(spec.generatedBy, 28)}`, {
      size: 8.5,
      color: [0.86, 0.93, 0.93],
    })
  }
  canvas.cursorY = bannerBottom - 14

  // Filter / context strip
  if (spec.filterSummary) {
    const stripH = 26
    const stripBottom = canvas.cursorY - stripH
    canvas.rect(MARGIN_X, stripBottom, CONTENT_WIDTH, stripH, { fill: PRIMARY_LIGHT, stroke: BORDER, lineWidth: 0.6 })
    canvas.text(MARGIN_X + 10, stripBottom + 9, truncate(spec.filterSummary, 98), { size: 8.5, color: TEXT_DARK })
    canvas.cursorY = stripBottom - 16
  }

  // KPI cards
  if (spec.kpis && spec.kpis.length > 0) {
    const kpis = spec.kpis.slice(0, 4)
    const gap = 10
    const cardW = (CONTENT_WIDTH - gap * (kpis.length - 1)) / kpis.length
    const cardH = 48
    const cardBottom = canvas.cursorY - cardH
    kpis.forEach((kpi, idx) => {
      const cx = MARGIN_X + idx * (cardW + gap)
      canvas.rect(cx, cardBottom, cardW, cardH, { fill: WHITE, stroke: BORDER, lineWidth: 0.6 })
      canvas.rect(cx, cardBottom, 3, cardH, { fill: ACCENT })
      canvas.text(cx + 10, cardBottom + 31, truncate(kpi.label, 24), { size: 8, color: MUTED })
      canvas.text(cx + 10, cardBottom + 11, truncate(String(kpi.value), 16), { size: 15, bold: true, color: TEXT_DARK })
    })
    canvas.cursorY = cardBottom - 20
  }

  // Table sections
  spec.sections.forEach((section) => {
    canvas.ensureSpace(64, drawContinuationHeader)
    canvas.text(MARGIN_X, canvas.cursorY, section.title, { size: 11, bold: true, color: PRIMARY })
    canvas.cursorY -= 14

    if (section.rows.length === 0) {
      canvas.rect(MARGIN_X, canvas.cursorY - 24, CONTENT_WIDTH, 24, { fill: ROW_ALT, stroke: BORDER, lineWidth: 0.5 })
      canvas.text(MARGIN_X + 10, canvas.cursorY - 15, section.emptyMessage ?? 'Sin registros disponibles.', {
        size: 8.5,
        color: MUTED,
      })
      canvas.cursorY -= 38
      return
    }

    const totalWeight = section.columns.reduce((sum, col) => sum + (col.widthWeight ?? 1), 0) || 1
    const colWidths = section.columns.map((col) => ((col.widthWeight ?? 1) / totalWeight) * CONTENT_WIDTH)
    const colOffsets: number[] = []
    let accX = MARGIN_X
    for (const width of colWidths) {
      colOffsets.push(accX)
      accX += width
    }

    const drawHeader = () => {
      const headerH = 22
      canvas.rect(MARGIN_X, canvas.cursorY - headerH, CONTENT_WIDTH, headerH, {
        fill: PRIMARY_LIGHT,
        stroke: BORDER,
        lineWidth: 0.5,
      })
      section.columns.forEach((col, colIdx) => {
        const x = colOffsets[colIdx]
        const w = colWidths[colIdx]
        if (col.align === 'right') {
          canvas.textRight(x + w - 8, canvas.cursorY - 14, col.header, { size: 8.2, bold: true, color: PRIMARY })
        } else {
          canvas.text(x + 8, canvas.cursorY - 14, col.header, { size: 8.2, bold: true, color: PRIMARY })
        }
      })
      canvas.cursorY -= headerH
    }

    const onPageBreak = () => {
      drawContinuationHeader()
      drawHeader()
    }

    drawHeader()
    const rowH = 19
    section.rows.forEach((row, rowIdx) => {
      canvas.ensureSpace(rowH + 6, onPageBreak)
      const yBottom = canvas.cursorY - rowH
      canvas.rect(MARGIN_X, yBottom, CONTENT_WIDTH, rowH, {
        fill: rowIdx % 2 === 1 ? ROW_ALT : WHITE,
        stroke: BORDER,
        lineWidth: 0.4,
      })
      section.columns.forEach((col, colIdx) => {
        const x = colOffsets[colIdx]
        const w = colWidths[colIdx]
        const maxChars = Math.max(6, Math.floor((w - 14) / 4.4))
        const cell = truncate(row[colIdx] ?? '—', maxChars)
        if (col.align === 'right') {
          canvas.textRight(x + w - 8, yBottom + 6, cell, { size: 8, color: TEXT_DARK })
        } else {
          canvas.text(x + 8, yBottom + 6, cell, { size: 8, color: TEXT_DARK })
        }
      })
      canvas.cursorY -= rowH
    })

    canvas.cursorY -= 18
  })

  return canvas.finalize()
}

export function downloadPdfReport(spec: PdfReportSpec): string {
  const safePrefix = spec.filenamePrefix.replace(/[^a-z0-9-_]+/gi, '-').toLowerCase() || 'reporte'
  const filename = `${safePrefix}-${formatDateStamp()}.pdf`
  const bytes = buildPdfReportBytes(spec)
  const blob = new Blob([bytes.buffer as ArrayBuffer], { type: 'application/pdf' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  if (typeof URL.revokeObjectURL === 'function') {
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return filename
}
