import assert from 'node:assert/strict'
import test from 'node:test'
import { farmerAudio, preparePlayback } from './farmerAudio.js'

function environment(t) {
  const calls = []
  let socket
  const source = { connect() {}, start() { calls.push('start') } }
  const originals = { AudioContext: globalThis.AudioContext, WebSocket: globalThis.WebSocket }
  t.after(() => Object.assign(globalThis, originals))
  globalThis.AudioContext = class {
    constructor() { calls.push('context') }
    async resume() { calls.push('resume') }
    async decodeAudioData(data) { calls.push(data.byteLength); return {} }
    createBufferSource() { return source }
    async close() { calls.push('closed') }
  }
  globalThis.WebSocket = class {
    constructor() { socket = this }
    send(data) { if (typeof data === 'string') calls.push(data === 'end' ? 'end' : JSON.parse(data).type) }
    close() {}
  }
  const options = {
    accountId: 'test', text: 'नमस्ते', onState: value => calls.push(value),
    onError: () => calls.push('error'), onFinish: () => calls.push('end'),
  }
  return { calls, source, options, socket: () => socket }
}

test('gesture unlocks one context before the reply and playback uses it once', async t => {
  const { calls, source, options, socket } = environment(t)
  const playback = preparePlayback()
  assert.deepEqual(calls, ['context', 'resume'])
  assert.equal(socket(), undefined)
  await Promise.resolve()
  const media = farmerAudio({ ...options, playback })
  t.after(media.cancel)
  await Promise.resolve()
  socket().onopen()
  socket().onmessage({ data: '{"type":"ready"}' })
  socket().onmessage({ data: new ArrayBuffer(32) })
  socket().onmessage({ data: '{"type":"done"}' })
  await new Promise(resolve => setImmediate(resolve))
  source.onended()
  assert.deepEqual(calls, ['context', 'resume', 'resume', 'synthesize', 32, 'start', 'playing', 'closed', 'end'])
})

test('cancel before resume never opens a speech socket', async t => {
  const { calls, options, socket } = environment(t)
  farmerAudio({ ...options, playback: preparePlayback() }).cancel()
  await Promise.resolve()
  assert.equal(socket(), undefined)
  assert.equal(calls.at(-1), 'closed')
})

test('unavailable audio can be skipped without blocking a text turn', t => {
  environment(t)
  globalThis.AudioContext = undefined
  assert.equal(preparePlayback(), null)
})

async function listen(t, autoSend = true) {
  const { calls, socket } = environment(t)
  const original = globalThis.AudioWorkletNode
  const devices = Object.getOwnPropertyDescriptor(navigator, 'mediaDevices')
  t.after(() => {
    globalThis.AudioWorkletNode = original
    if (devices) Object.defineProperty(navigator, 'mediaDevices', devices)
    else delete navigator.mediaDevices
  })
  const track = { stop() { calls.push('stopped') } }
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true, value: { getUserMedia: async () => ({ getTracks: () => [track] }) },
  })
  Object.assign(AudioContext.prototype, {
    sampleRate: 16000, audioWorklet: { async addModule() {} },
    createMediaStreamSource: () => ({ connect: node => node }),
  })
  const port = { postMessage: event => calls.push(event) }
  globalThis.AudioWorkletNode = class {
    port = port
    connect() {}
    disconnect() {}
  }
  const results = []
  const media = farmerAudio({
    accountId: 'test', autoSend, onState: state => calls.push(state),
    onError: reason => calls.push(reason), onFinish: (...args) => results.push(args),
  })
  t.after(media.cancel)
  await new Promise(resolve => setImmediate(resolve))
  socket().onopen()
  const event = type => socket().onmessage({ data: JSON.stringify({ type, text: type === 'partial' ? 'न' : 'नमस्ते' }) })
  event('ready')
  function frames(count, amplitude = 0) {
    const data = new Int16Array(1600).fill(amplitude).buffer
    for (let i = 0; i < count; i++) port.onmessage({ data })
  }
  return { calls, media, frames, event, results, flush: () => port.onmessage({ data: null }) }
}

test('a brief pause continues listening and sustained quiet sends only the final transcript once', async t => {
  const { calls, frames, event, results, flush } = await listen(t)
  frames(15)
  frames(4, 2500)
  event('partial')
  frames(12)
  frames(3, 2000)
  frames(12, 60)
  assert.ok(!calls.includes('flush'))
  frames(2)
  assert.equal(calls.filter(x => x === 'flush').length, 1)
  assert.ok(calls.includes('stopped'))
  flush()
  assert.equal(calls.at(-1), 'end')
  assert.deepEqual(results, [])
  event('final')
  event('final')
  assert.deepEqual(results, [['नमस्ते', true]])
})

test('silence and a single click release the microphone without sending', async t => {
  const { calls, frames, results } = await listen(t)
  frames(1, 5000)
  frames(79)
  assert.ok(calls.includes('stopped'))
  assert.equal(calls.at(-1), 'empty')
  assert.ok(!calls.includes('end'))
  assert.deepEqual(results, [])
})

for (const autoSend of [true, false]) {
  test('manual stop keeps an editable draft with auto-send ' + autoSend, async t => {
    const { calls, frames, media, flush, event, results } = await listen(t, autoSend)
    frames(4, 3000)
    frames(autoSend ? 5 : 20)
    assert.ok(!calls.includes('flush'))
    media.stop()
    flush()
    event('final')
    assert.deepEqual(results, [['नमस्ते', false]])
  })
}

test('cancel during transcription ignores a late final', async t => {
  const { frames, media, flush, event, results } = await listen(t)
  frames(3, 1500)
  frames(13)
  flush()
  media.cancel()
  event('final')
  assert.deepEqual(results, [])
})

test('successive replies share the unlocked context and finish only after playback', async t => {
  const { calls, source, options, socket } = environment(t)
  const shared = preparePlayback({ sampleRate: 16000 })
  for (const text of ['नमस्ते', 'कितनी बोरी?']) {
    const media = farmerAudio({ ...options, text, shared })
    await Promise.resolve()
    socket().onopen()
    socket().onmessage({ data: '{"type":"ready"}' })
    socket().onmessage({ data: new ArrayBuffer(32) })
    socket().onmessage({ data: '{"type":"done"}' })
    await new Promise(resolve => setImmediate(resolve))
    assert.equal(calls.at(-1), 'playing')
    source.onended()
    assert.equal(calls.at(-1), 'end')
    media.cancel()
  }
  assert.equal(calls.filter(value => value === 'context').length, 1)
  assert.equal(calls.filter(value => value === 'start').length, 2)
  assert.ok(!calls.includes('closed'))
  await shared.close()
  assert.equal(calls.at(-1), 'closed')
})
