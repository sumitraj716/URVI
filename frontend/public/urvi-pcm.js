// The 16 kHz audio context supplies mono float samples. Emit 100 ms PCM frames.
class UrviPCM extends AudioWorkletProcessor {
  constructor() {
    super()
    this.frame = new DataView(new ArrayBuffer(3200))
    this.offset = 0
    this.port.onmessage = () => {
      if (this.offset) this.flush()
      this.port.postMessage(null)
      this.stopped = true
    }
  }

  flush() {
    this.port.postMessage(this.frame.buffer, [this.frame.buffer])
    this.frame = new DataView(new ArrayBuffer(3200))
    this.offset = 0
  }

  process(inputs) {
    if (this.stopped) return false
    for (const sample of inputs[0][0] ?? []) {
      this.frame.setInt16(this.offset, Math.max(-1, Math.min(1, sample)) * 32767, true)
      this.offset += 2
      if (this.offset === 3200) this.flush()
    }
    return true
  }
}
registerProcessor('urvi-pcm', UrviPCM)
