import assert from 'node:assert/strict'
import test from 'node:test'
import { openVoice } from './voice.js'

function setup(text) {
  const sent = []
  const events = []
  let socket
  class Socket {
    constructor(path) {
      assert.equal(path, '/api/speech/stream')
      socket = this
    }
    send(value) { sent.push(value) }
    close() { this.closed = true }
    event(type, text) { this.onmessage({ data: JSON.stringify({ type, text }) }) }
  }
  const controls = openVoice({
    accountId: 'example', text,
    onPartial: value => events.push(['partial', value]),
    onFallback: value => events.push(['fallback', value]),
    onAudio: value => events.push(['audio', value]),
    onFinish: value => events.push(['finished', value]),
    onError: () => events.push(['failed']),
  }, Socket)
  socket.onopen()
  return { socket, controls, sent, events }
}

test('sends PCM after ready and keeps partial speech separate from the final text', () => {
  const { socket, controls, sent, events } = setup()
  const frame = new ArrayBuffer(3200)
  assert.throws(() => controls.send(frame))
  socket.event('ready')
  assert.throws(() => controls.send(new ArrayBuffer(641)))
  controls.send(frame)
  socket.event('partial', 'दू')
  controls.end()
  assert.throws(() => controls.send(frame))
  socket.event('final', 'दू बोरी')
  socket.onclose()
  assert.deepEqual(JSON.parse(sent[0]), { type: 'transcribe', account_id: 'example' })
  assert.deepEqual(sent.slice(1), [frame, 'end'])
  assert.deepEqual(events, [['partial', 'दू'], ['finished', 'दू बोरी']])
})

test('plays chunks in order and waits for done', () => {
  const { socket, sent, events } = setup('नमस्ते')
  socket.event('ready')
  const chunk = new ArrayBuffer(1024)
  socket.onmessage({ data: chunk })
  assert.deepEqual(events, [['audio', chunk]])
  socket.event('done')
  assert.deepEqual(JSON.parse(sent[0]), { type: 'synthesize', account_id: 'example', text: 'नमस्ते' })
  assert.equal(events[1][0], 'finished')
})

test('cancellation ignores late events and never submits a transcript', () => {
  const { socket, controls, events } = setup()
  socket.event('ready')
  controls.cancel()
  socket.event('final', 'yes')
  socket.onclose()
  assert.equal(socket.closed, true)
  assert.deepEqual(events, [])
})

test('early close, unexpected final and network backlog each fail once', () => {
  for (const mode of ['close', 'early', 'backlog']) {
    const { socket, controls, events } = setup()
    socket.event('ready')
    if (mode === 'early') socket.event('final', 'yes')
    if (mode === 'backlog') {
      socket.bufferedAmount = 65000
      controls.send(new ArrayBuffer(3200))
    }
    socket.onclose()
    socket.onerror()
    assert.deepEqual(events, [['failed']])
  }
})

test('reports the local backup before audio or the replacement final transcript', () => {
  for (const text of [undefined, 'hello']) {
    const { socket, controls, events } = setup(text)
    socket.event('ready')
    if (!text) {
      controls.send(new ArrayBuffer(3200))
      controls.end()
    }
    socket.onmessage({ data: JSON.stringify({ type: 'fallback', provider: 'local' }) })
    if (text) {
      socket.onmessage({ data: new ArrayBuffer(1000) })
      socket.event('done')
    } else {
      socket.event('final', 'दू बोरी')
    }
    assert.deepEqual(events[0], ['fallback', 'local'])
    assert.equal(events.at(-1)[0], 'finished')
  }
})
