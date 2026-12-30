import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchProfiles, isServerSlow, onServerSlowChange, SLOW_AFTER_MS } from './api'

describe('waking-up detection', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('is slow only while a request is pending past the threshold', async () => {
    let finish: (r: Response) => void = () => {}
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => (finish = resolve))))
    const changes: boolean[] = []
    const stop = onServerSlowChange(() => changes.push(isServerSlow()))

    const pending = fetchProfiles()
    await vi.advanceTimersByTimeAsync(SLOW_AFTER_MS - 1)
    expect(isServerSlow()).toBe(false)
    await vi.advanceTimersByTimeAsync(1)
    expect(isServerSlow()).toBe(true)

    finish(new Response('[]', { status: 200 }))
    await pending
    expect(isServerSlow()).toBe(false)
    expect(changes).toEqual([true, false])
    stop()
  })

  it('a fast request never shows the message', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('[]', { status: 200 })))
    await fetchProfiles()
    await vi.advanceTimersByTimeAsync(SLOW_AFTER_MS * 2)
    expect(isServerSlow()).toBe(false)
  })

  it('a failed request clears the message too', async () => {
    let fail: (e: Error) => void = () => {}
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((_, reject) => (fail = reject))))
    const pending = fetchProfiles().catch(() => 'down')
    await vi.advanceTimersByTimeAsync(SLOW_AFTER_MS)
    expect(isServerSlow()).toBe(true)
    fail(new TypeError('Failed to fetch'))
    expect(await pending).toBe('down')
    expect(isServerSlow()).toBe(false)
  })
})
