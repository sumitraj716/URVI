import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import vm from 'node:vm'

test('worklet sends signed little-endian 100 ms frames and zero pads only the tail', () => {
  const frames = []
  let processor
  class AudioWorkletProcessor {
    port = { postMessage: data => frames.push(data) }
  }
  vm.runInNewContext(readFileSync(new URL('../public/urvi-pcm.js', import.meta.url), 'utf8'), {
    AudioWorkletProcessor,
    registerProcessor(name, Processor) {
      assert.equal(name, 'urvi-pcm')
      processor = new Processor()
    },
  })
  const samples = new Float32Array(1601)
  samples.set([-2, 0, 2])
  samples[1600] = 1
  assert.equal(processor.process([[samples]]), true)
  assert.equal(frames.length, 1)
  assert.equal(frames[0].byteLength, 3200)
  assert.deepEqual([...new Uint8Array(frames[0], 0, 6)], [1, 128, 0, 0, 255, 127])
  processor.port.onmessage()
  assert.equal(frames[1].byteLength, 3200)
  assert.equal(new DataView(frames[1]).getInt16(0, true), 32767)
  assert.ok(new Uint8Array(frames[1], 2).every(byte => byte === 0))
  assert.equal(frames[2], null)
  assert.equal(processor.process([[]]), false)
})
