import { speechPause } from './speechPause.js'
import { openVoice } from './voice.js'

// Unlock playback during the user's gesture, before waiting for the agent.
export function preparePlayback(options) {
  let context
  try {
    context = new AudioContext(options)
    context.resume().catch(() => {})
    return context
  } catch {
    context?.close().catch(() => {})
    return null
  }
}

// Each operation releases its own tracks and socket. Only the caller closes a shared context.
export function farmerAudio({ accountId, text, playback, shared, autoSend = false, onState, onPartial, onFinish, onError, onFallback }) {
  let stream, microphone, context, node, socket, timer, deadline
  let closed = false
  let ending = false
  let frames = 0
  const detect = speechPause()
  let sendFinal = false

  function releaseMic() {
    clearTimeout(timer)
    stream?.getTracks().forEach(track => track.stop())
    microphone?.disconnect?.()
    node?.disconnect()
  }

  function cancel() {
    closed = true
    clearTimeout(deadline)
    releaseMic()
    socket?.cancel()
    if (!shared && context && context.state !== 'closed') context.close().catch(() => {})
  }

  function finish(value) {
    if (closed) return
    cancel()
    onFinish(value, sendFinal)
  }

  function fail() {
    if (closed) return
    cancel()
    onError()
  }

  function stop(afterPause = false) {
    if (!closed && node && !ending) {
      ending = true
      sendFinal = afterPause
      onState('processing')
      node.port.postMessage('flush')
      stream.getTracks().forEach(track => track.stop())
    }
  }

  async function begin() {
    const recording = text === undefined
    context = shared ?? playback ?? new AudioContext(recording ? { sampleRate: 16000 } : {})
    if (!recording) deadline = setTimeout(fail, 3000)
    await context.resume()
    if (!recording) clearTimeout(deadline)
    if (closed) return
    if (recording) {
      if (context.sampleRate !== 16000) throw new Error('Unsupported sample rate')
      await context.audioWorklet.addModule('/urvi-pcm.js')
      if (closed) return
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } })
      if (closed) return releaseMic()
      stream.getTracks().forEach(track => { track.onended = fail })
    }
    if (!recording) deadline = setTimeout(fail, 50000)
    const chunks = []
    socket = openVoice({
      accountId, text, onError: fail, onPartial, onFallback,
      onReady(input) {
        if (!recording || closed) return
        try {
          node = new AudioWorkletNode(context, 'urvi-pcm')
          node.port.onmessage = ({ data }) => {
            if (closed) return
            try {
              if (data && frames < 300) {
                input.send(data)
                frames++
                if (!ending && autoSend) {
                  const event = detect(data)
                  if (event === 'empty') {
                    cancel()
                    return onError('empty')
                  }
                  if (event === 'pause') stop(true)
                }
                if (frames === 300) stop()
              } else if (!data) {
                releaseMic()
                if (!frames) return fail()
                input.end()
              }
            } catch { fail() }
          }
          node.onprocessorerror = fail
          microphone = context.createMediaStreamSource(stream)
          microphone.connect(node).connect(context.destination)
          timer = setTimeout(stop, 29500)
          onState('recording')
        } catch { fail() }
      },
      onAudio: chunk => chunks.push(chunk),
      async onFinish(result) {
        if (recording) return finish(result)
        try {
          const data = await new Blob(chunks).arrayBuffer()
          const audio = await context.decodeAudioData(data)
          if (closed) return
          const source = context.createBufferSource()
          source.buffer = audio
          source.connect(context.destination)
          source.onended = () => finish()
          source.start()
          onState('playing')
          clearTimeout(deadline)
        } catch { fail() }
      },
    })
  }

  if (text === undefined) deadline = setTimeout(fail, 55000)
  begin().catch(fail)
  return { cancel, stop }
}
