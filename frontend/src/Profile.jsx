import React, { useEffect, useState } from 'react'
import { fields, prepareDetails, profileRequest } from './profile.js'

const primary = 'cursor-pointer rounded-full bg-[#164933] px-5 py-3 text-sm font-semibold text-white disabled:opacity-50'
const secondary = 'cursor-pointer px-3 py-2 text-sm font-semibold underline underline-offset-4'

export default function Profile({ user }) {
  const [saved, setSaved] = useState(null)
  const [draft, setDraft] = useState({})
  const [mode, setMode] = useState('loading')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const farm = user.role === 'kisan'
  const editing = mode === 'edit'
  const reviewing = mode === 'review' || mode === 'saving'

  function transition(next) {
    setMode(next)
    setError('')
    setNotice('')
  }

  async function sync(change) {
    transition(change ? 'saving' : 'loading')
    try {
      const result = await profileRequest(user, change)
      setSaved(result)
      setDraft(result?.details ?? {})
      setMode(result ? 'view' : 'edit')
      if (change) setNotice('Profile saved.')
    } catch (err) {
      if (err.cause === 'session' || err.cause === 'conflict') {
        setMode('blocked')
        setDraft({})
        setSaved(null)
      } else {
        setMode(change ? 'edit' : 'retry')
      }
      setError(err.constructor === Error ? err.message : 'Connection failed. Please retry.')
    }
  }

  useEffect(() => { sync() }, [])

  function review(event) {
    event.preventDefault()
    try {
      setDraft(prepareDetails(user.role, Object.fromEntries(new FormData(event.currentTarget))))
      transition('review')
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <section className="space-y-4 border-t border-green-950/10 pt-5 text-left">
      <h3 className="text-xl font-bold">
        {reviewing ? 'Review your details' : farm ? 'Farm profile' : 'Shop profile'}
      </h3>
      {error && <p role="alert" className="text-red-800">{error}</p>}
      {mode === 'loading' && <p role="status">Loading profile…</p>}
      {mode === 'blocked' && <button className={secondary} onClick={() => window.location.reload()}>Reload</button>}
      {mode === 'retry' && <button className={secondary} onClick={() => sync()}>Try again</button>}
      {editing && (
        <form onSubmit={review} className="grid gap-4 sm:grid-cols-2">
          {fields[user.role].map(({ key, label, optional, ...attrs }) => (
            <label key={key} className={`min-w-0 text-sm font-medium ${key === 'shop_address' ? 'sm:col-span-2' : ''}`}>
              {label}
              <input name={key} defaultValue={draft[key] ?? ''} required={!optional} {...attrs}
                className="mt-1 block w-full rounded-xl border border-green-950/20 bg-stone-50 p-3 text-base font-normal focus:outline-green-800" />
            </label>
          ))}
          <div className="flex items-center gap-3 sm:col-span-2">
            <button className={primary}>Review details</button>
            {saved && <button type="button" className={secondary} onClick={() => {
              setDraft(saved.details)
              transition('view')
            }}>Cancel</button>}
          </div>
        </form>
      )}
      {(reviewing || mode === 'view') && <>
        <dl className="grid grid-cols-2 gap-4 rounded-2xl bg-stone-50 p-4">
          {fields[user.role].map(({ key, label }) => (
            <div key={key} className={key === 'shop_address' ? 'col-span-2' : ''}>
              <dt className="text-sm text-green-950/70">{label}</dt>
              <dd className="font-semibold wrap-anywhere">{draft[key] ?? '—'}</dd>
            </div>
          ))}
        </dl>
        {reviewing && !farm && saved && <p className="text-sm">Saving hides shared stock until you share it again in Inventory.</p>}
        {reviewing ? <div className="flex gap-3">
          <button className={primary} disabled={mode === 'saving'} onClick={() => sync({
            version: saved?.version ?? 0, confirmed: true, details: draft,
          })}>{mode === 'saving' ? 'Saving…' : 'Confirm and save'}</button>
          <button className={secondary} disabled={mode === 'saving'} onClick={() => transition('edit')}>Go back</button>
        </div> : <div className="flex items-center gap-4">
          <button className={primary} onClick={() => transition('edit')}>Edit profile</button>
          <span role="status">{notice}</span>
        </div>}
      </>}
    </section>
  )
}
