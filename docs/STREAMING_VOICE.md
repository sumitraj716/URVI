# Streaming voice

URVI supports one interruptible speech operation per same-origin WebSocket. Kisan and Vyapari share the same backend voice. The existing file conversion endpoints remain available. The [Kisan interface](../README.md#ask-urvi-as-a-farmer) connects microphone and playback controls to this transport.

## Try a synthetic round trip

Follow the [backend speech setup](../README.md#try-elevenlabs-speech), run Vite in development mode and sign in to a test account at http://127.0.0.1:5173. The example below uses a short Hindi greeting and two provider operations, which may consume credits. It uses no microphone, stores no audio files and makes no agent requests. Run in that page's developer console with a browser supporting Web Audio and ES modules.

```js
const { openVoice } = await import('/src/voice.js')
const accountId = (await (await fetch('/api/auth/me')).json()).id
const audio = []
await new Promise((resolve, reject) => openVoice({
  accountId, text: 'नमस्ते, मैं उर्वी हूँ। आपको कितनी बोरी यूरिया चाहिए?',
  onFallback: () => console.log('Using local speech output'),
  onAudio: chunk => audio.push(chunk), onFinish: resolve, onError: reject,
}))
const decoder = new OfflineAudioContext(1, 1, 16000)
const clip = await decoder.decodeAudioData(await new Blob(audio).arrayBuffer())
const samples = clip.getChannelData(0)
let partials = 0
let timer
const voice = openVoice({
  accountId,
  onReady(input) {
    let offset = 0
    timer = setInterval(() => {
      if (offset >= samples.length) {
        clearInterval(timer)
        input.end()
        return
      }
      const frame = new DataView(new ArrayBuffer(3200))
      for (let i = 0; i < 1600 && offset < samples.length; i++, offset++) {
        frame.setInt16(2 * i, 32767 * Math.max(-1, Math.min(1, samples[offset])), true)
      }
      input.send(frame.buffer)
    }, 100)
  },
  onFallback: () => console.log('Using local recognition'),
  onPartial() { partials++ },
  onFinish(text) {
    console.log({ chunks: audio.length, partials, greeting: text.includes('नमस्ते'),
      product: /यूरिया|युरिया|urea/i.test(text) })
  },
  onError() { clearInterval(timer); console.warn('Stream interrupted') },
})
```

To interrupt this example during transcription, run `clearInterval(timer)` and `voice.cancel()`. Real capture clients must release microphone tracks and stop queued playback on cancellation, error, account change or sign-out. The example buffers the MP3 for conversion into a synthetic input. For incremental playback, feed the ordered bytes to a single streaming MP3 decoder. Individual chunks are not independent files.

## Wire protocol

Connect to `/api/speech/stream` using ws locally or wss over HTTPS with the authenticated cookie and a matching Origin. Keep credentials out of URLs. Send one JSON start message within five seconds, substituting the UUID returned by GET /api/auth/me. Only the documented fields are accepted. Wait for `{"type":"ready"}` before sending audio. Ready indicates local acceptance, not provider success.

| Operation | Start message | Exchange |
| --- | --- | --- |
| Listen | `{"type":"transcribe","account_id":"<UUID>"}` | Send binary frames, then the literal text frame `end`. Receive zero or more `{"type":"partial","text":"…"}` updates followed by one `{"type":"final","text":"…"}`. |
| Speak | `{"type":"synthesize","account_id":"<UUID>","text":"नमस्ते"}` | Receive ordered binary MP3 chunks followed by `{"type":"done"}`. |

- Use raw 16 kHz mono signed 16-bit little-endian PCM without headers. Each frame must be 640–16,000 bytes and even in size. Send 3,200 bytes every 100 ms for up to 30 seconds. The adapter retains one frame for the provider's manual commit.
- Partial text replaces the previous hypothesis. Only final text is eligible for review. Never turn a spoken answer into a decision. Keep passwords, pickup codes and other sensitive information out of speech.
- One active stream per account per worker. Streams share the existing conversion limits. Each operation has 45 seconds. Text input and individual transcript events are limited to 500 characters, MP3 output to 5 MiB. An installed [local fallback](SPEECH_FALLBACK.md) can take over before audio playback or after interrupted recognition. It signals `{"type":"fallback","provider":"local"}` before local audio or final text. Discard earlier hypotheses. Local recognition produces no partial results.
- Close the socket to interrupt either operation. Discard incomplete results. Successful operations send a terminal event before close code 1000. A rejected upgrade can return HTTP 403. After acceptance, 1008 indicates validation or session failure, 1013 indicates capacity limits and 1011 indicates service failure or timeout.
- Deployment proxies must preserve the Origin, public Host and scheme and support WebSocket upgrades. Use TLS in deployment. Avoid protocol debug logs. Restrict incoming frame sizes at the server or proxy as well as in the application.

## Kisan microphone

The browser measures the energy of existing 100 ms PCM frames. Two consecutive frames above the initial threshold start speech detection. After 13 quiet frames it flushes the worklet and sends the stream end marker. Only a nonempty final transcript can start the normal authenticated message request. Eight seconds without detected speech cancels capture. With Listen after replies enabled, the microphone reopens only after an eligible spoken reply finishes in a visible microphone-started session. End conversation, manual stop, timeout, failure, hidden page or a screen-only answer ends the loop. A new tap is then required. Each question and spoken reply uses two of the ten speech operations available per account per minute.

Background noise can delay sending or trigger a false start. Quiet voices may be missed and long pauses can split a request. For manual review, disable Auto-send voice before recording or press Stop before the pause. The recording limit also keeps the transcript editable. Cancel abandons the current audio operation.
