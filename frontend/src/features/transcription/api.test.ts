import { afterEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '@/stores/auth-store'
import { createTranscriptionStream } from './api'

class FakeWebSocket {
  static readonly CONNECTING = 0
  static readonly OPEN = 1
  static readonly CLOSED = 3
  static instances: FakeWebSocket[] = []
  readonly url: string | URL
  readonly sent: Array<string | ArrayBuffer> = []
  readyState: number = FakeWebSocket.CONNECTING
  onopen: (() => void) | null = null
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onerror: (() => void) | null = null
  onclose: (() => void) | null = null

  constructor(url: string) {
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  send(payload: string | ArrayBuffer): void {
    this.sent.push(payload)
  }

  close(): void {
    this.readyState = WebSocket.CLOSED
    this.onclose?.()
  }

  emitOpen(): void {
    this.readyState = WebSocket.OPEN
    this.onopen?.()
  }

  emitMessage(payload: Record<string, unknown>): void {
    this.onmessage?.({ data: JSON.stringify(payload) } as MessageEvent<string>)
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
  FakeWebSocket.instances = []
  useAuthStore.getState().clearSession()
})

describe('transcription stream', () => {
  it('opens an authenticated stream, sends protocol frames and receives transcript events', () => {
    vi.stubGlobal('WebSocket', FakeWebSocket)
    useAuthStore.setState({ accessToken: 'access-token', status: 'authenticated', user: null })
    const events: Record<string, unknown>[] = []
    const stream = createTranscriptionStream('quy', { onEvent: (event) => events.push(event) })
    const socket = FakeWebSocket.instances[0]

    expect(String(socket.url)).toContain('/ws?access_token=access-token')
    socket.emitOpen()
    expect(JSON.parse(socket.sent[0] as string)).toEqual({
      type: 'audio_start',
      encoding: 'pcm_s16le',
      sample_rate_hz: 16_000,
      channels: 1,
      language_code: 'quy',
      timeslice_ms: 500,
    })

    stream.sendAudio(new Uint8Array([1, 2, 3, 4]))
    expect(socket.sent[1]).toBeInstanceOf(ArrayBuffer)
    socket.emitMessage({ type: 'transcript', status: 'final', text: 'hola', language_code: 'quy' })
    expect(events).toEqual([{ type: 'transcript', status: 'final', text: 'hola', language_code: 'quy' }])

    stream.stop()
    expect(JSON.parse(socket.sent[2] as string)).toEqual({ type: 'audio_stop' })
  })

  it('reports socket failures through the stable error callback', () => {
    vi.stubGlobal('WebSocket', FakeWebSocket)
    const onError = vi.fn()
    const stream = createTranscriptionStream('ayr', { onEvent: vi.fn(), onError })
    void stream.ready.catch(() => undefined)
    FakeWebSocket.instances[0].onerror?.()
    expect(onError).toHaveBeenCalledWith('No se pudo conectar con el servicio de transcripción.')
  })
})
