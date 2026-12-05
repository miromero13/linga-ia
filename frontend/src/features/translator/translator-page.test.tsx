import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { TranslatorPage } from './translator-page'
import { apiRequest } from '@/lib/api-client'

vi.mock('@/lib/api-client', () => ({ apiRequest: vi.fn() }))

const context = { id: 'ctx-1', patient_language: { code: 'qu', label: 'Quechua' }, professional_language: { code: 'es-BO', label: 'Castellano' }, expires_at: '', lease_seconds: 60 }
const audioData = new Blob(['spoken audio'], { type: 'audio/webm' })
let recorder: { state: string; ondataavailable?: (event: { data: Blob }) => void; onstop?: () => void; start: ReturnType<typeof vi.fn>; stop: ReturnType<typeof vi.fn> }
let track: { stop: ReturnType<typeof vi.fn>; enabled: boolean }
let stream: { getTracks: () => unknown[]; getAudioTracks: () => unknown[] }

beforeEach(() => {
  track = { stop: vi.fn(), enabled: true }
  stream = { getTracks: () => [track], getAudioTracks: () => [track] }
  recorder = { state: 'inactive', start: vi.fn(function (this: typeof recorder) { this.state = 'recording' }), stop: vi.fn(function (this: typeof recorder) { this.state = 'inactive'; this.ondataavailable?.({ data: audioData }); this.onstop?.() }) }
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: vi.fn().mockResolvedValue(stream) } })
  const RecorderMock = vi.fn(function () { return recorder })
  Object.assign(RecorderMock, { isTypeSupported: vi.fn(() => true) })
  Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: RecorderMock })
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn(() => 'blob:translated') })
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() })
  HTMLMediaElement.prototype.play = vi.fn().mockResolvedValue(undefined)
  vi.mocked(apiRequest).mockImplementation(async (path, init) => {
    if (path.endsWith('/turns') && init?.method === 'POST') return { turn_id: 'turn-1', max_recording_seconds: 60, max_audio_bytes: 5242880 } as never
    if (path.endsWith('/process')) return { source_transcript: 'recognized words', translated_text: 'translated words', audio_base64: btoa('mp3'), audio_mime_type: 'audio/mpeg' } as never
    return context as never
  })
})

afterEach(() => { cleanup(); vi.clearAllMocks() })

describe('staged translator', () => {
  it('reserves, records locally, releases the mic before processing, and shows both server texts with MP3 replay', async () => {
    render(<TranslatorPage contextId="ctx-1" />)
    await screen.findByRole('button', { name: /Habla el paciente/ })
    fireEvent.click(screen.getByRole('button', { name: /Habla el paciente/ }))
    await waitFor(() => expect(recorder.start).toHaveBeenCalled())
    fireEvent.click(screen.getByRole('button', { name: 'Detener' }))
    await screen.findByText('recognized words')
    expect(track.stop).toHaveBeenCalled()
    expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/ctx-1/turns/turn-1/process', expect.objectContaining({ method: 'POST', body: expect.stringContaining('"speaker":"patient"') }))
    expect(screen.getByText('recognized words')).toBeInTheDocument()
    expect(screen.getByText('translated words')).toBeInTheDocument()
    expect(URL.createObjectURL).toHaveBeenCalledWith(expect.objectContaining({ type: 'audio/mpeg' }))
  })

  it('fixes the professional speaker before recording and cancels a reserved turn without submitting', async () => {
    render(<TranslatorPage contextId="ctx-1" />)
    await screen.findByRole('button', { name: /Habla Doctor\/a/ })
    fireEvent.click(screen.getByRole('button', { name: /Habla Doctor\/a/ }))
    await waitFor(() => expect(recorder.start).toHaveBeenCalled())
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar intervención' }))
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/ctx-1/turns/turn-1/cancel', expect.objectContaining({ method: 'POST' })))
    expect(apiRequest).not.toHaveBeenCalledWith(expect.stringContaining('/process'), expect.anything())
    expect(track.stop).toHaveBeenCalled()
  })

  it('cancels a reservation that resolves after the user already cancelled', async () => {
    let resolveReservation!: (value: unknown) => void
    vi.mocked(apiRequest).mockImplementation((path) => path.endsWith('/turns') ? new Promise((resolve) => { resolveReservation = resolve }) as never : Promise.resolve(context as never))
    render(<TranslatorPage contextId="ctx-1" />)
    await screen.findByRole('button', { name: /Habla el paciente/ })
    fireEvent.click(screen.getByRole('button', { name: /Habla el paciente/ }))
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/ctx-1/turns', expect.anything()))
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar intervención' }))
    resolveReservation({ turn_id: 'late-turn', max_recording_seconds: 60, max_audio_bytes: 5242880 })
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/ctx-1/turns/late-turn/cancel', expect.objectContaining({ method: 'POST' })))
    expect(navigator.mediaDevices.getUserMedia).not.toHaveBeenCalled()
    expect(apiRequest).not.toHaveBeenCalledWith(expect.stringContaining('/process'), expect.anything())
  })

  it('shows microphone permission failure and releases its server reservation', async () => {
    vi.mocked(navigator.mediaDevices.getUserMedia).mockRejectedValue(new DOMException('Denied', 'NotAllowedError'))
    render(<TranslatorPage contextId="ctx-1" />)
    await screen.findByRole('button', { name: /Habla el paciente/ })
    fireEvent.click(screen.getByRole('button', { name: /Habla el paciente/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Permití el acceso al micrófono')
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/ctx-1/turns/turn-1/cancel', expect.objectContaining({ method: 'POST' })))
    expect(track.stop).not.toHaveBeenCalled()
  })

  it('stops tracks when getUserMedia resolves after cancellation', async () => {
    let resolveMic!: (value: typeof stream) => void
    vi.mocked(navigator.mediaDevices.getUserMedia).mockReturnValue(new Promise((resolve) => { resolveMic = resolve as (value: typeof stream) => void }))
    render(<TranslatorPage contextId="ctx-1" />)
    await screen.findByRole('button', { name: /Habla el paciente/ })
    fireEvent.click(screen.getByRole('button', { name: /Habla el paciente/ }))
    await waitFor(() => expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalled())
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar intervención' }))
    resolveMic(stream as never)
    await waitFor(() => expect(track.stop).toHaveBeenCalled())
    expect(recorder.start).not.toHaveBeenCalled()
    expect(apiRequest).not.toHaveBeenCalledWith(expect.stringContaining('/process'), expect.anything())
  })

  it('discards process results that resolve after cancellation', async () => {
    let resolveProcess!: (value: unknown) => void
    vi.mocked(apiRequest).mockImplementation(async (path) => {
      if (path.endsWith('/turns')) return { turn_id: 'turn-1', max_recording_seconds: 60, max_audio_bytes: 5242880 } as never
      if (path.endsWith('/process')) return new Promise((resolve) => { resolveProcess = resolve }) as never
      return context as never
    })
    render(<TranslatorPage contextId="ctx-1" />)
    await screen.findByRole('button', { name: /Habla el paciente/ })
    fireEvent.click(screen.getByRole('button', { name: /Habla el paciente/ }))
    await waitFor(() => expect(recorder.start).toHaveBeenCalled())
    fireEvent.click(screen.getByRole('button', { name: 'Detener' }))
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith(expect.stringContaining('/process'), expect.anything()))
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar intervención' }))
    resolveProcess({ source_transcript: 'late source', translated_text: 'late translation', audio_base64: btoa('mp3'), audio_mime_type: 'audio/mpeg' })
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith('/translator/contexts/ctx-1/turns/turn-1/cancel', expect.objectContaining({ method: 'POST' })))
    expect(screen.queryByText('late source')).not.toBeInTheDocument()
    expect(URL.createObjectURL).not.toHaveBeenCalled()
  })

  it('reports unsupported recording APIs without reserving a server turn', async () => {
    Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: undefined })
    render(<TranslatorPage contextId="ctx-1" />)
    await screen.findByRole('button', { name: /Habla el paciente/ })
    fireEvent.click(screen.getByRole('button', { name: /Habla el paciente/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('no admite grabación')
    expect(apiRequest).not.toHaveBeenCalledWith(expect.stringContaining('/turns'), expect.anything())
  })

  it('keeps clinical inline rendering compact', async () => {
    const { container } = render(<TranslatorPage contextId="ctx-1" workflow="vitals" inline />)
    await screen.findByRole('button', { name: 'Grabar' })
    expect(container.querySelector('main')).toBeNull()
    expect(screen.getByRole('region', { name: 'Traductor clínico' })).toBeInTheDocument()
  })
})
