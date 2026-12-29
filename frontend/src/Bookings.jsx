import React, { useEffect, useState } from 'react'
import { actions, bookingRequest, labels, total } from './bookings.js'

const primary = 'rounded-full bg-[#164933] px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50'
const link = 'px-2 py-2 text-sm font-semibold underline underline-offset-4'
const field = 'mt-1 block w-full rounded-xl border border-green-950/20 bg-white p-3 font-normal'
const confirmLabels = {
  accept: 'Confirm acceptance', reject: 'Confirm rejection', ready: 'Confirm ready',
  cancel: 'Confirm cancellation', collect: 'Confirm pickup',
}
const failure = err => err.constructor === Error ? err.message : 'Connection failed. Check bookings before retrying.'

function Summary({ item, bags }) {
  return <div className="space-y-1 wrap-anywhere">
    <h3 className="font-bold">{item.name} · {Number(item.bag_kg)} kg</h3>
    <p>{item.shop_name} · {item.district} · {item.pin_code}</p>
    <p>{bags} {bags === 1 ? 'bag' : 'bags'} · {total(item.price_inr, bags)}{item.price_inr != null && ' total'}</p>
  </div>
}

export function Reservation({ user, item, cancel, done }) {
  const [quantity, setQuantity] = useState('1')
  const bags = Number(quantity)
  const [review, setReview] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function confirm() {
    setBusy(true)
    try {
      await bookingRequest(user, { item_id: item.id, bags, version: item.version })
      done()
    } catch (err) {
      setError(failure(err))
      setBusy(false)
    }
  }

  return <div className="space-y-4 rounded-2xl bg-stone-50 p-4">
    {review ? <Summary item={item} bags={bags} /> : <>
      <h3 className="font-bold">{item.name} · {Number(item.bag_kg)} kg</h3>
      <p>{item.shop_name} · {item.district} · {item.pin_code}</p>
      <p>{item.price_inr == null ? 'Price not listed' : total(item.price_inr, 1) + ' per bag'}</p>
    </>}
    {error && <p role="alert" className="text-red-800">{error}</p>}
    {review ? <>
      <p>These bags will be held while the shop reviews your request. Wait for “Ready” before visiting.</p>
      <button className={primary} disabled={busy || !!error} onClick={confirm}>Confirm booking</button>
      <button className={link} disabled={busy} onClick={() => setReview(false)}>Go back</button>
    </> : <form className="space-y-3" onSubmit={event => {
      event.preventDefault()
      setError('')
      setReview(true)
    }}>
      <label className="block">Bags ({item.bags} available)
        <input type="number" name="quantity" min="1" max={item.bags} required value={quantity} onChange={event => setQuantity(event.target.value)} className={field} />
      </label>
      <button className={primary}>Review booking</button>
    </form>}
    <button className={link} disabled={busy} onClick={cancel}>Back to results</button>
  </div>
}

export default function Bookings({ user }) {
  const [orders, setOrders] = useState([])
  const [selection, setSelection] = useState(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [past, setPast] = useState(false)
  const farmer = user.role === 'kisan'

  async function load() {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      setOrders(await bookingRequest(user))
    } catch (err) {
      setOrders([])
      setError(failure(err))
    } finally { setBusy(false) }
  }

  useEffect(() => { load() }, [])

  async function confirm(event) {
    event.preventDefault()
    const { order, action } = selection
    const data = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      const updated = await bookingRequest(user, {
        ...data, action, expected_status: order.status,
      }, order.id)
      setOrders(orders.map(row => row.id === updated.id ? updated : row))
      setSelection(null)
      setNotice(action === 'collect' ? 'Pickup confirmed and sale recorded.' : 'Booking ' + updated.status + '.')
    } catch (err) {
      if (err.cause === 'session') {
        setSelection(null)
        setOrders([])
      }
      setError(failure(err))
    } finally { setBusy(false) }
  }

  const finished = order => ['collected', 'cancelled', 'rejected'].includes(order.status)
  const visible = orders.filter(order => finished(order) === past)
  return <section className="space-y-4 text-left">
    <div className="flex items-center justify-between">
      <h2 className="text-xl font-bold">{farmer ? 'My bookings' : 'Shop bookings'}</h2>
      {!selection && <button className={link} disabled={busy} onClick={load}>Refresh</button>}
    </div>
    {error && <p role="alert" className="text-red-800">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {busy && <p role="status">Updating…</p>}
    {selection ? <form className="space-y-4 rounded-2xl bg-stone-50 p-4" onSubmit={confirm}>
      <h3 className="font-bold">{labels[selection.action]} · #{selection.order.id.slice(0, 8)}</h3>
      {selection.action === 'collect' && <>
        <p>Confirming pickup records a sale at the price below.</p>
        {selection.order.price_inr == null && <label className="block">Agreed price per bag (₹)
          <input className={field} type="number" required min="0.01" max="99999999.99" step="0.01"
            name="price_inr" onChange={({ target }) => setSelection({
              ...selection, agreed: target.validity.valid ? target.value : null,
            })} />
        </label>}
      </>}
      <Summary item={{ ...selection.order, price_inr: selection.order.price_inr ?? selection.agreed }} bags={selection.order.bags} />
      {['cancel', 'reject'].includes(selection.action) && <p>The reserved bags will return to available stock.</p>}
      {selection.action === 'ready' && <label className="block">Pickup instructions for the farmer
        <input className={field} name="instructions" required maxLength={240} pattern=".*\S.*" />
      </label>}
      {selection.action === 'collect' && <label className="block">Farmer’s 12-character URVI code
        <input className={field} name="code" required autoComplete="off" maxLength={12} pattern="[a-zA-Z0-9]{12}" />
      </label>}
      <button className={primary} disabled={busy}>{confirmLabels[selection.action]}</button>
      <button className={link} type="button" disabled={busy} onClick={() => { setSelection(null); setError('') }}>Go back</button>
    </form> : <>
      <div className="flex gap-2">{['Active', 'History'].map((label, i) =>
        <button key={label} aria-pressed={past === Boolean(i)} onClick={() => setPast(Boolean(i))}
          className="rounded-full border border-green-950/20 px-4 py-2 text-sm aria-pressed:bg-[#eaf1da]">{label} ({orders.filter(o => finished(o) === Boolean(i)).length})</button>)}</div>
      {!busy && !error && !visible.length && <p>{past ? 'No past bookings.' : 'No active bookings.'}</p>}
      {visible.map(order => <article key={order.id} className="space-y-3 rounded-2xl border border-green-950/15 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <small>#{order.id.slice(0, 8)} · {new Date(order.created_at).toLocaleDateString()}</small>
          <strong className="rounded-full bg-[#eaf1da] px-3 py-1 text-sm capitalize">{order.status}</strong>
        </div>
        <Summary item={order} bags={order.bags} />
        {order.instructions && <p className="wrap-anywhere">Pickup · {order.instructions}</p>}
        {order.pickup_code && <p className="rounded-xl bg-stone-50 p-3">Show only at pickup · URVI code
          <strong className="block font-mono text-lg tracking-wider">{order.pickup_code}</strong></p>}
        <div className="flex flex-wrap gap-2">{actions(user.role, order.status).map(action =>
          <button key={action} className={primary} disabled={busy} onClick={() => {
            setError(''); setNotice(''); setSelection({ order, action })
          }}>{labels[action]}</button>)}</div>
      </article>)}
    </>}
  </section>
}
