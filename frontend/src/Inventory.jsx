import { Reservation } from './Bookings.jsx'
import React, { useEffect, useState } from 'react'
import { filterItems, prepareChange, stockRequest } from './inventory.js'
import { profileRequest } from './profile.js'

const primary = 'rounded-full bg-[#164933] px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50'
const link = 'py-2 text-sm font-semibold underline underline-offset-4'
const field = 'mt-1 block w-full min-w-0 rounded-xl border border-green-950/20 bg-white p-3 text-base font-normal'
const labels = { create: 'Add fertilizer', receive: 'Receive', remove: 'Remove', settings: 'Settings', archive: 'Archive', restore: 'Restore' }
const money = value => value == null ? 'Price not listed' : '₹' + Number(value).toLocaleString('en-IN', { minimumFractionDigits: 2 }) + ' / bag'
const pack = item => item.name + ' · ' + Number(item.bag_kg) + ' kg'

function Editor({ action, item, profile, busy, cancel, save }) {
  const [draft, setDraft] = useState(null)
  const [error, setError] = useState('')
  const create = action === 'create'
  const adjust = ['receive', 'remove'].includes(action)
  const settings = action === 'settings'
  const shop = profile?.details

  function review(event) {
    event.preventDefault()
    try {
      setError('')
      setDraft(prepareChange(action, item, Object.fromEntries(new FormData(event.currentTarget)), profile))
    } catch (err) { setError(err.message) }
  }

  return <div className="space-y-4 rounded-2xl bg-stone-50 p-4">
    <h3 className="wrap-anywhere font-bold">{labels[action]} {item && '· ' + pack(item)}</h3>
    <form hidden={!!draft} className="space-y-3 text-sm font-medium" onSubmit={review}>
      {create && <>
        <label className="block">Fertilizer name and grade<input className={field} name="name" maxLength={100} required /></label>
        <label className="block">Bag weight (kg)<input className={field} name="bag_kg" type="number" min="0.001" step="0.001" max="9999.999" required /></label>
      </>}
      {(create || adjust) && <label className="block">{create ? 'Opening bags' : 'Bags to ' + action}
        <input className={field} type="number" name="bags" min={create ? 0 : 1}
          max={action === 'remove' ? item.bags : 1000000000} required /></label>}
      {adjust && <label className="block">Reason<input className={field} name="reason" maxLength={160} required /></label>}
      {(create || settings) && <>
        <label className="block">Low-stock alert at (bags)<input className={field} type="number" name="threshold"
          min="0" max="1000000000" defaultValue={item?.threshold ?? 5} required /></label>
        <label className="block">Price per bag (₹, optional)<input className={field} type="number" name="price_inr"
          min="0.01" max="99999999.99" step="0.01" defaultValue={item?.price_inr ?? ''} /></label>
      </>}
      {settings && (shop ? <label className="block"><input type="checkbox" name="share" defaultChecked={item.shared} /> Share with signed-in farmers</label>
        : <p>Complete your shop profile to share availability.</p>)}
      {action === 'archive' && <p>Hide this empty item and keep its history.</p>}
      {action === 'restore' && <p>Return this item to private stock.</p>}
      {error && <p role="alert">{error}</p>}
      <button className={primary}>Review</button>
    </form>
    {draft && <div className="space-y-2 wrap-anywhere">
      {create && <p>{pack(draft)} · {draft.bags} bags</p>}
      {adjust && <p>{item.bags} → {item.bags + (action === 'receive' ? draft.bags : -draft.bags)} bags · {draft.reason}</p>}
      {(settings || create) && <>
        <p>{money(draft.price_inr)} · Alert at {draft.threshold} bags</p>
        <p>{draft.shared_profile_version
          ? 'Share this pack, price and available count with farmers under ' + [shop.shop_name, shop.district, shop.pin_code].join(' · ')
          : 'Private to your shop'}</p>
      </>}
      <button className={primary} disabled={busy} onClick={() => save(draft)}>Confirm and save</button>
      <button className={link + ' ml-3'} disabled={busy} onClick={() => setDraft(null)}>Go back</button>
    </div>}
    <button className={link} disabled={busy} onClick={cancel}>Cancel</button>
  </div>
}

export default function Inventory({ user, onBooked }) {
  const retailer = user.role === 'vyapari'
  const [items, setItems] = useState([])
  const [profile, setProfile] = useState(null)
  const [panel, setPanel] = useState(null)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('active')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)

  function close() { setPanel(null); setError('') }

  async function run(task) {
    setBusy(true)
    setError('')
    try { await task() } catch (err) {
      if (err.cause === 'session') {
        setItems([])
        setLoaded(false)
        setPanel(null)
        setProfile(null)
      }
      setError(err.constructor === Error ? err.message : 'Connection failed. Refresh before retrying.')
    } finally { setBusy(false) }
  }

  async function load() {
    const [rows, shop] = await Promise.all([stockRequest(user), retailer ? profileRequest(user) : null])
    setItems(rows)
    setProfile(shop)
    setLoaded(true)
  }

  useEffect(() => { run(load) }, [])

  function save(change) {
    run(async () => {
      const suffix = panel.item ? '/' + panel.item.id : ''
      await stockRequest(user, suffix, change)
      close()
      setLoaded(false)
      setFilter('active')
      setSearch('')
      await load()
    })
  }

  const visible = filterItems(items, search, filter)
  const low = items.filter(item => item.low_stock).length
  return <section className="space-y-4 text-left">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-xl font-bold">{retailer ? 'Inventory' : 'Available fertilizer'}</h2>
      {!panel && <button className={link} disabled={busy} onClick={() => run(load)}>Refresh</button>}
    </div>
    {error && <p role="alert" className="text-red-800">{error}</p>}
    {busy && <p role="status">Updating…</p>}
    {panel?.action === 'book' ? <Reservation user={user} item={panel.item} cancel={close} done={onBooked} /> : panel?.events ? <div className="space-y-3">
      <strong>{pack(panel.item)} · History</strong>
      {panel.events.map(event => <div key={event.version} className="rounded-xl bg-stone-50 p-3 wrap-anywhere">
        <b>{event.action} · {event.delta > 0 ? '+' : ''}{event.delta} → {event.balance} bags</b>
        <p>{event.reason}</p><small>{new Date(event.saved_at).toLocaleString()}</small>
      </div>)}
      <button className={link} onClick={close}>Back to inventory</button>
    </div> : panel ? <Editor {...panel} profile={profile} busy={busy} cancel={close} save={save} /> :
      loaded && <>
        {retailer && <>
          <button className={primary} onClick={() => setPanel({ action: 'create' })}>+ Add fertilizer</button>
          <div className="flex flex-wrap gap-2">{[['active', 'Active'], ['low', 'Low stock (' + low + ')'], ['archived', 'Archived']].map(([key, title]) =>
            <button key={key} aria-pressed={filter === key} className="rounded-full border border-green-950/20 px-3 py-2 text-sm aria-pressed:bg-[#eaf1da]"
              onClick={() => setFilter(key)}>{title}</button>)}</div>
        </>}
        {!retailer && <p className="text-sm">Stock and prices are reported by shops. Refresh for updates.</p>}
        <input type="search" aria-label="Search stock" className={field} value={search}
          onChange={event => setSearch(event.target.value)} placeholder={retailer ? 'Find fertilizer' : 'Fertilizer, shop, district or PIN'} />
        {!visible.length && <p>{search ? 'No matches.' : retailer ? 'No items in this view.' : 'No shops are sharing available stock.'}</p>}
        {visible.map(item => <article key={item.id} className="space-y-2 rounded-2xl border border-green-950/15 p-4 wrap-anywhere">
          <h3 className="font-bold">{pack(item)}</h3>
          <p>{item.bags} available {retailer && <>· {item.reserved} reserved </>}· {money(item.price_inr)}</p>
          {!retailer ? <>
            <p>{item.shop_name} · {item.district} · {item.pin_code}</p>
            <button className={primary} disabled={busy} onClick={() => setPanel({ action: 'book', item })}>Book</button>
          </> : <>
            <p className="text-sm">{item.shared ? 'Sharing enabled' : 'Private'} · Alert at {item.threshold}
              {item.low_stock && <b className="text-amber-800"> · {item.bags ? 'Low stock' : 'Out of stock'}</b>}</p>
            <div className="flex flex-wrap gap-x-4">
              {(item.archived ? ['restore'] : ['receive', ...(item.bags ? ['remove'] : item.reserved ? [] : ['archive']), 'settings']).map(action =>
                <button key={action} className={link} disabled={busy} onClick={() => setPanel({ item, action })}>{labels[action]}</button>)}
              <button className={link} disabled={busy} onClick={() => run(async () => {
                const events = await stockRequest(user, '/' + item.id + '/history')
                setPanel({ item, events })
              })}>History</button>
            </div>
          </>}
        </article>)}
      </>}
  </section>
}
