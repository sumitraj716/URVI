import React, { useEffect, useState } from 'react'
import { total } from './bookings.js'
import { stockRequest } from './inventory.js'
import { gross, salesRequest } from './sales.js'

const primary = 'rounded-full bg-[#164933] px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50'
const field = 'mt-1 block w-full rounded-xl border border-green-950/20 bg-white p-3'
const date = new Intl.DateTimeFormat('en-IN', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata',
})

function WalkIn({ items, save, cancel }) {
  const [item, setItem] = useState(items[0])
  const [draft, setDraft] = useState(null)

  function review(event) {
    event.preventDefault()
    const { bags, price_inr } = Object.fromEntries(new FormData(event.currentTarget))
    setDraft({ item_id: item.id, version: item.version, bags: Number(bags), price_inr })
  }

  return <div className="space-y-4 rounded-2xl bg-stone-50 p-4">
    <h3 className="font-bold">Walk-in sale</h3>
    {!item ? <p>No bags available for sale.</p> : draft ? <>
      <p className="wrap-anywhere">{item.name} · {Number(item.bag_kg)} kg</p>
      <p>{draft.bags} × {total(draft.price_inr, 1)} = <strong>{total(draft.price_inr, draft.bags)}</strong></p>
      <p>Recording this sale will leave {item.bags - draft.bags} bags available.</p>
      <button className={primary} onClick={() => save(draft)}>Confirm sale</button>
    </> : <form className="space-y-3" onSubmit={review}>
      <p>For a booking, confirm pickup in Bookings instead.</p>
      <label className="block">Fertilizer
        <select className={field} value={item.id} onChange={e => setItem(items.find(i => i.id === e.target.value))}>
          {items.map(i => <option key={i.id} value={i.id}>{i.name} · {Number(i.bag_kg)} kg</option>)}
        </select>
      </label>
      <label className="block">Bags ({item.bags} available)
        <input className={field} type="number" name="bags" min="1" max={item.bags} required defaultValue="1" />
      </label>
      <label className="block">Price per bag (₹)
        <input key={item.id} className={field} type="number" name="price_inr" min="0.01"
          max="99999999.99" step="0.01" defaultValue={item.price_inr ?? ''} required />
      </label>
      <button className={primary}>Review sale</button>
    </form>}
    <button className="ml-2 underline" onClick={cancel}>Cancel</button>
  </div>
}

export default function Sales({ user }) {
  const [report, setReport] = useState(null)
  const [items, setItems] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(true)

  async function run(task) {
    setBusy(true)
    setError('')
    setNotice('')
    setItems(null)
    try {
      await task()
    } catch (err) {
      setReport(null)
      setError(err.constructor === Error ? err.message : 'Connection failed. Check sales before retrying.')
    } finally { setBusy(false) }
  }

  function load(period) {
    return run(async () => setReport(await salesRequest(user, period)))
  }

  useEffect(() => { load('today') }, [])

  function start() {
    run(async () => setItems((await stockRequest(user)).filter(i => !i.archived && i.bags > 0)))
  }

  function save(draft) {
    run(async () => {
      const receipt = await salesRequest(user, null, draft)
      setNotice('Sale recorded · ' + gross(receipt.total_inr))
      setReport(await salesRequest(user, 'today'))
    })
  }

  return <section className="space-y-4 text-left">
    <div className="flex items-center justify-between">
      <h2 className="text-xl font-bold">Shop sales</h2>
      {!items && <button className="underline" disabled={busy} onClick={() => load(report?.period ?? 'today')}>Refresh</button>}
    </div>
    {error && <p role="alert" className="text-red-800">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {busy ? <p role="status">Updating…</p> : items ?
      <WalkIn items={items} save={save} cancel={() => setItems(null)} /> : report && <>
        <button className={primary} onClick={start}>New walk-in sale</button>
        <label className="block">Reporting period (IST)
          <select className={field} value={report.period} onChange={e => load(e.target.value)}>
            <option value="today">Today</option><option value="7d">Last 7 days</option>
            <option value="30d">Last 30 days</option><option value="all">All time</option>
          </select>
        </label>
        <div className="rounded-2xl bg-[#eaf1da] p-4 wrap-anywhere">
          Gross sales <strong className="block text-2xl">{gross(report.total_inr)}</strong>
          Bags sold · {report.bags} &nbsp; Transactions · {report.sales.length}
        </div>
        {!report.sales.length && <p>No sales in this period.</p>}
        {report.sales.map(s => <article key={s.id} className="space-y-1 rounded-2xl border border-green-950/15 p-4 wrap-anywhere">
          <small>{date.format(new Date(s.sold_at))} IST · {s.booking_id ? 'Booking #' + s.booking_id.slice(0, 8) : 'Walk-in'}</small>
          <h3 className="font-bold">{s.name} · {Number(s.bag_kg)} kg</h3>
          <p>{s.bags} × {gross(s.price_inr)} = <strong>{gross(s.total_inr)}</strong></p>
        </article>)}
      </>}
  </section>
}
