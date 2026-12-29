// One interruptible speech operation. The caller owns capture and playback.
export function openVoice({ accountId, text, onReady, onFallback, onPartial, onAudio, onFinish, onError },
  Socket = WebSocket) {
  const listening = text === undefined
  const socket = new Socket('/api/speech/stream')
  socket.binaryType = 'arraybuffer'
  let stage = 'opening'

  function cancel() {
    if (stage === 'closed') return
    stage = 'closed'
    socket.close()
  }

  function fail() {
    if (stage === 'closed') return
    cancel()
    onError?.(new Error('Voice stream interrupted. Please try again.'))
  }

  const controls = {
    cancel,
    send(frame) {
      if (!listening || stage !== 'ready') throw new Error('Voice input is unavailable.')
      if (!(frame instanceof ArrayBuffer) || frame.byteLength < 640 ||
          frame.byteLength > 16000 || frame.byteLength % 2) throw new Error('Invalid PCM frame.')
      if (socket.bufferedAmount > 64000) return fail()
      socket.send(frame)
    },
    end() {
      if (!listening || stage !== 'ready') throw new Error('Voice input is unavailable.')
      stage = 'ending'
      socket.send('end')
    },
  }
  socket.onopen = () => {
    if (stage !== 'opening') return
    socket.send(JSON.stringify({
      type: listening ? 'transcribe' : 'synthesize', account_id: accountId, text,
    }))
  }
  socket.onclose = socket.onerror = fail
  socket.onmessage = ({ data }) => {
    if (stage === 'closed') return
    if (data instanceof ArrayBuffer) {
      if (listening || stage !== 'ready') return fail()
      return onAudio?.(data)
    }
    let event
    try {
      event = JSON.parse(data)
    } catch {
      return fail()
    }
    if (event?.type === 'ready' && stage === 'opening') {
      stage = 'ready'
      return onReady?.(controls)
    }
    if (event?.type === 'fallback' && event.provider === 'local' && stage !== 'opening') {
      return onFallback?.('local')
    }
    if (listening && stage !== 'opening' && typeof event?.text === 'string') {
      if (event.type === 'partial') return onPartial?.(event.text)
      if (event.type === 'final' && stage === 'ending') {
        cancel()
        return onFinish?.(event.text)
      }
    }
    if (!listening && stage === 'ready' && event?.type === 'done') {
      cancel()
      return onFinish?.()
    }
    fail()
  }
  return controls
}
