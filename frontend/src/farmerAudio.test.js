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
    send(data) { calls.push(JSON.parse(data).type) }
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
