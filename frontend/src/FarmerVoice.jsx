import React, { useEffect, useRef, useState } from 'react'
import { farmerAudio, preparePlayback } from './farmerAudio.js'
import { farmerTurn, spokenReply } from './kisan.js'

const solid = 'rounded-full bg-[#164933] px-5 py-3 font-semibold text-white disabled:opacity-50'
const link = 'min-h-11 px-2 text-sm font-semibold underline underline-offset-4 disabled:opacity-50'
const greeting = 'नमस्ते जी, मैं उर्वी हूँ। आराम से बताइए, मैं सुन रही हूँ।'
const labels = {
  starting: 'Opening microphone…', recording: 'Stop recording', processing: 'Transcribing…',
  loading: 'Preparing audio…', playing: 'Playing reply…', idle: 'Tap to speak',
}
const bars = [9, 18, 12, 32, 20, 42, 24]

function Wave() {
  return <span aria-hidden="true" className="flex items-center gap-1">
    {bars.map(height => <i key={height} className="w-1 rounded-full bg-[#92b883]" style={{ height }} />)}
  </span>
}

function Pack({ item }) {
  return <div className="space-y-1 text-sm">
    <strong className="text-base">{item.name}{item.bag_kg && ' · ' + item.bag_kg + ' kg'}</strong>
    <p>{[item.shop_name, item.district, item.pin_code].filter(Boolean).join(' · ')}</p>
    {item.status && <p>#{item.id.slice(0, 8)} · {item.status}</p>}
  </div>
}

function Details({ turn, send, busy, onBookings }) {
  const review = turn.draft?.review
  if (review) {
    const booking = review.action === 'book'
    return <section className="space-y-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-left">
      <h3 className="text-lg font-bold">{booking ? 'Review booking' : 'Review cancellation'}</h3>
      <Pack item={review.target} />
      <p>{review.bags} bags · {review.price_inr == null ? 'Price not listed' : '₹' + review.price_inr + ' per bag'}</p>
      {review.total_inr != null && <p className="font-bold">Total ₹{review.total_inr}</p>}
      <p className="text-sm">{booking ? 'Confirmation reserves these bags and sends a request.' : 'Confirmation releases the reserved bags.'}</p>
      <div className="flex flex-wrap gap-2">
        <button className={solid} disabled={busy} onClick={() => send({ decision: 'confirm' })}>
          {booking ? 'Confirm booking' : 'Confirm cancellation'}
        </button>
        <button className={link} disabled={busy} onClick={() => send({ decision: 'discard' })}>Discard</button>
      </div>
    </section>
  }
  const options = turn.draft?.choices ?? turn.answer?.listings ?? []
  const choose = turn.draft?.missing.includes('target_id')
  return <>
    {options.map(item => <div key={item.id} className="rounded-xl border border-green-950/15 p-3 text-left">
      <Pack item={item} />
      <p className="text-sm">{item.bags} bags {item.status ? 'booked' : 'available'} · {item.price_inr == null ? 'Price not listed' : '₹' + item.price_inr + ' per bag'}</p>
      {(choose || turn.answer) && <button className={link} disabled={busy}
        onClick={() => send({ target_id: item.id })}>{choose ? 'Choose this option' : 'Choose pack'}</button>}
    </div>)}
    {turn.answer?.bookings?.map(item => <div className="rounded-xl bg-stone-50 p-3 text-left" key={item.id}>
      <Pack item={item} /><p>{item.bags} bags</p>
    </div>)}
    {(turn.stage === 'completed' || turn.answer?.bookings?.length > 0) &&
      <button className={link} onClick={onBookings}>View bookings</button>}
  </>
}

export default function FarmerVoice({ user, onBookings }) {
  const [turn, setTurn] = useState(null)
  const [sent, setSent] = useState('')
  const [draft, setDraft] = useState('')
  const [partial, setPartial] = useState('')
  const [audio, setAudio] = useState('idle')
  const [local, setLocal] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [locked, setLocked] = useState(false)
  const [autoSend, setAutoSend] = useState(true)
  const [speak, setSpeak] = useState(true)
  const [followUp, setFollowUp] = useState(true)
  const [handsFree, setHandsFree] = useState(false)
  const session = useRef(null)
  const prepared = useRef(null)
  const media = useRef(null)
  const pending = useRef(null)
  const input = useRef(null)
  const recording = audio === 'recording'
  const active = audio !== 'idle'
  const review = turn?.stage === 'review'
  const reply = spokenReply(turn)

  function releasePrepared() {
    prepared.current?.close().catch(() => {})
    prepared.current = null
  }

  function endSession() {
    session.current?.close().catch(() => {})
    session.current = null
    setHandsFree(false)
  }

  function stopMedia() {
    endSession()
    releasePrepared()
    media.current?.cancel()
    media.current = null
    setPartial('')
    setAudio('idle')
  }

  useEffect(() => {
    const hide = () => { if (document.hidden) stopMedia() }
    document.addEventListener('visibilitychange', hide)
    return () => {
      document.removeEventListener('visibilitychange', hide)
      media.current?.cancel()
      session.current?.close().catch(() => {})
      session.current = null
      releasePrepared()
      pending.current?.abort()
    }
  }, [])

  function start(text, playback, currentTurn = turn) {
    if (media.current || pending.current) return
    if (!text && autoSend && speak && !session.current) {
      if (followUp) {
        session.current = preparePlayback({ sampleRate: 16000 })
        if (!session.current) return setError('Voice unavailable. Check browser audio or type your question.')
        setHandsFree(true)
      } else {
        prepared.current = preparePlayback()
      }
    }
    setAudio(text ? 'loading' : 'starting')
    setError('')
    if (!text) setLocal('')
    media.current = farmerAudio({
      accountId: user.id, text, playback, shared: session.current, autoSend, onState: setAudio, onPartial: setPartial,
      onFallback() {
        setPartial('')
        if (text) {
          setLocal(previous => previous.includes('Lekha') ? previous : (previous + ' Using the backup voice, Lekha.').trim())
        } else {
          setLocal('Local transcription · Check the product and quantity carefully.')
        }
      },
      onFinish(result, sendFinal) {
        media.current = null
        setAudio('idle')
        setPartial('')
        if (text && session.current) {
          if (document.hidden) return endSession()
          // Wait for actual playback completion and carry the server's latest turn ID.
          return start(undefined, undefined, currentTurn)
        }
        if (!text) {
          setDraft(result)
          if (autoSend && sendFinal && result?.trim() && !document.hidden) {
            send({ message: result }, true, currentTurn)
          } else {
            endSession()
            releasePrepared()
            input.current?.focus()
          }
        }
      },
      onError(reason) {
        stopMedia()
        if (reason === 'empty') return setError('No speech detected. Tap the microphone and try again.')
        setError(text ? 'Could not play audio. Check the tab sound and try again.' :
          'Could not record or transcribe. Check microphone access or type your request.')
      },
    })
  }

  function reset() {
    setTurn(null)
    setSent('')
    setDraft('')
    setError('')
    setLocal('')
  }

  async function send(body, fromMic = false, currentTurn = turn) {
    if (pending.current || media.current) return
    const controller = new AbortController()
    pending.current = controller
    if (!fromMic && speak && !body.decision) prepared.current = preparePlayback()
    setBusy(true)
    setError('')
    try {
      const result = await farmerTurn(user, currentTurn, body,
        AbortSignal.any([controller.signal, AbortSignal.timeout(75000)]))
      if (controller.signal.aborted) return
      if (result.stage === 'discarded' && currentTurn?.stage !== 'review') {
        reset()
        return
      }
      setTurn(result)
      setSent(body.message?.trim() ?? '')
      setDraft('')
      if (!fromMic) setLocal('')
      const speech = spokenReply(result)
      if (speech && speak && !document.hidden && !body.decision) {
        if (session.current || prepared.current) {
          const playback = prepared.current
          prepared.current = null
          pending.current = null
          start(speech, playback, result)
        } else if (!fromMic || !followUp) {
          setError('Automatic audio unavailable. Tap Listen to reply.')
        }
      }
    } catch (err) {
      if (controller.signal.aborted) return
      if (body.decision || ['session', 'stale'].includes(err.cause)) {
        reset()
      }
      if (err.cause === 'session') setLocked(true)
      setError(body.decision === 'confirm' ? 'Could not verify the change. Check Bookings before trying again.' :
        err.constructor === Error ? err.message : 'Connection failed. Start again if needed.')
    } finally {
      if (!media.current) endSession()
      releasePrepared()
      pending.current = null
      setBusy(false)
    }
  }

  return <section aria-label="Kisan voice assistant" className="space-y-3 [overflow-wrap:anywhere]">
    {handsFree && <div className="sticky top-0 z-10 flex items-center justify-between rounded-xl bg-green-50 px-3 text-sm font-semibold">
      <span role="status">{busy ? 'Working…' : recording ? 'Listening… pause to send' : labels[audio]}</span>
      <button className={link} onClick={stopMedia}>End conversation</button>
    </div>}
    {turn && <div className="space-y-3" aria-live="polite">
      {sent && <p className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-sm bg-[#164933] px-4 py-2 text-left text-white">{sent}</p>}
      {!review && <div className="rounded-2xl rounded-bl-sm bg-[#eef4e4] p-4 text-left">
        <h3 className="mb-1 text-xs font-bold tracking-widest">URVI</h3>
        <p>{turn.reply}</p>
        {reply && <button className={link} disabled={busy || active} onClick={() => start(reply)}>Listen to reply</button>}
      </div>}
      <Details turn={turn} send={send} busy={busy || active} onBookings={onBookings} />
    </div>}
    {!review && !locked && <>
      <div className="flex flex-wrap items-center justify-center gap-x-4 text-sm">
        <label className="flex min-h-11 items-center gap-2 font-semibold">
          <input type="checkbox" className="size-5 accent-green-900" checked={autoSend} disabled={busy || active}
            onChange={event => setAutoSend(event.target.checked)} />
          Auto-send voice
        </label>
        <label className="flex min-h-11 items-center gap-2 font-semibold">
          <input type="checkbox" className="size-5 accent-green-900" checked={speak} disabled={busy || (active && !['loading', 'playing'].includes(audio))}
            onChange={event => {
              setSpeak(event.target.checked)
              if (audio === 'loading' || audio === 'playing') stopMedia()
            }} />
          Speak replies
        </label>
        {autoSend && speak && <label className="flex min-h-11 items-center gap-2 font-semibold">
          <input type="checkbox" className="size-5 accent-green-900" checked={followUp} disabled={busy || active}
            onChange={event => setFollowUp(event.target.checked)} />
          Listen after replies
        </label>}
        {!turn && <button type="button" className={link} disabled={busy || active}
          onClick={() => start(greeting)}>Hear URVI</button>}
      </div>
      {!turn && <h3 lang="hi" className="pt-2 text-xl font-semibold">बताइए, क्या मदद करूँ?</h3>}
      <div className="flex items-center justify-center gap-2 py-2 min-[360px]:gap-5">
        <Wave />
        <button type="button" aria-label={labels[audio]} disabled={busy || (active && !recording)}
          onClick={() => recording ? media.current.stop() : start()}
          className={'grid size-20 shrink-0 place-items-center rounded-full text-white shadow-lg ring-8 disabled:opacity-60 ' +
            (recording ? 'bg-red-700 ring-red-100' : 'bg-[#164933] ring-[#eaf1da] hover:bg-green-800')}>
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
            {recording ? <rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor" /> :
              <><rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v4M9 22h6" /></>}
          </svg>
        </button>
        <span className="rotate-180"><Wave /></span>
      </div>
      {!handsFree && <div role="status" className="font-semibold">{recording && autoSend ? 'Listening… pause to send' : labels[audio]}
        {active && <button className={link} onClick={stopMedia}>Cancel</button>}
      </div>}
      <p className="text-sm text-stone-600">{autoSend ? 'Pause to send automatically. Tap stop to edit first.' : 'Tap stop, check your words and send.'} {autoSend && speak && followUp && 'The mic reopens after each spoken answer and stops after 8 seconds of silence. '}Speech may go to ElevenLabs. General chat and recent messages may go to the AI provider. Keep private details and pickup codes out of chat.</p>
      {local && <p role="status" className="rounded-xl bg-amber-50 p-2 text-sm text-amber-950">{local}</p>}
      <form className="space-y-2 text-left" onSubmit={event => { event.preventDefault(); send({ message: draft }) }}>
        <label className="block text-sm font-semibold" htmlFor="kisan-request">Check or type your request</label>
        {draft && !active && !busy && <p className="text-sm">Check your words, then tap Send to URVI.</p>}
        <textarea id="kisan-request" rows="2" ref={input} maxLength={500} readOnly={active || busy}
          className="block w-full rounded-xl border border-green-950/25 bg-stone-50 p-3 focus:outline-green-800"
          placeholder="जैसे, आज मन नहीं लग रहा है या यूरिया कहाँ मिलेगी?" value={['starting', 'recording', 'processing'].includes(audio) ? partial : draft} onChange={event => setDraft(event.target.value)} />
        <div className="flex flex-wrap items-center justify-between gap-2">
          {turn && <button className={link} type="button" disabled={active || busy}
            onClick={() => turn.turn_id ? send({ decision: 'discard' }) : reset()}>
            Start over
          </button>}
          <button className={solid + ' ml-auto'} disabled={!draft.trim() || active || busy}>Send to URVI</button>
        </div>
      </form>
    </>}
    {busy && !handsFree && <p role="status">Working…</p>}
    {error && <p role="alert" className="text-red-800">{error}</p>}
  </section>
}
