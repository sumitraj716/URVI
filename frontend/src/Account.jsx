import React, { useEffect, useState } from 'react'
import FarmerVoice from './FarmerVoice.jsx'
import Bookings from './Bookings.jsx'
import Inventory from './Inventory.jsx'
import Sales from './Sales.jsx'
import Profile from './Profile.jsx'
import { auth } from './auth.js'

const primary = 'w-full rounded-full bg-[#164933] p-3 font-semibold text-white hover:bg-green-900 disabled:opacity-50'
const field = 'mt-1 block w-full rounded-xl border border-green-950/20 bg-stone-50 p-3 font-normal focus:outline-green-800'

export default function Account() {
  const [user, setUser] = useState(null)
  const [tab, setTab] = useState(0)
  const [register, setRegister] = useState(false)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')

  async function run(action, credentials) {
    setBusy(true)
    setError('')
    try {
      const account = await auth(action, credentials)
      setUser(account)
      setRegister(false)
      setTab(account?.role === 'kisan' ? 3 : 0)
    } catch (err) {
      setError(err.constructor === Error ? err.message : 'Connection failed. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { run('me') }, [])

  function submit(event) {
    event.preventDefault()
    const form = event.currentTarget
    const credentials = Object.fromEntries(new FormData(form))
    form.elements.password.value = ''
    run(register ? 'register' : 'login', credentials)
  }

  const tabs = user?.role === 'kisan'
    ? [[3, 'Ask URVI'], [1, 'Find fertilizer'], [2, 'Bookings'], [0, 'My profile']]
    : [[0, 'My profile'], [1, 'Inventory'], [2, 'Bookings'], [3, 'Sales']]

  return (
    <div className="border-b border-green-950/10 p-6 sm:px-10">
      {user ? (
        <div className="space-y-4 text-center">
          <h2 className="break-all text-2xl font-bold">नमस्ते, {user.username}!</h2>
          <p>Signed in as <strong>{user.role === 'kisan' ? 'Kisan' : 'Vyapari'}</strong></p>
          <nav className="grid grid-cols-2 rounded-2xl bg-stone-100 p-1 text-sm font-semibold sm:grid-cols-4 sm:rounded-full">
            {tabs.map(([i, label]) =>
              <button key={label} aria-pressed={tab === i} onClick={() => setTab(i)}
                className="flex-1 rounded-full py-3 text-xs sm:text-sm aria-pressed:bg-white aria-pressed:shadow-sm">{label}</button>)}
          </nav>
          {tab === 3 && user.role === 'kisan' && !busy && <FarmerVoice key={user.id} user={user} onBookings={() => setTab(2)} />}
          {tab === 0 && <Profile key={user.id} user={user} />}
          {tab === 1 && <Inventory key={user.id} user={user} onBooked={() => setTab(2)} />}
          {tab === 2 && <Bookings key={user.id} user={user} />}
          {tab === 3 && user.role === 'vyapari' && <Sales key={user.id} user={user} />}
          <button className="cursor-pointer p-2 font-semibold underline underline-offset-4" disabled={busy} onClick={() => run('logout')}>Sign out</button>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <h2 className="text-2xl font-bold">{register ? 'Create a Kisan account' : 'Sign in'}</h2>
          <label className="block font-medium">Username
            <input className={field} autoComplete="username" name="username" required
              pattern="[A-Za-z0-9_]{3,40}" maxLength={40} autoCapitalize="none" />
          </label>
          <label className="block font-medium">Password
            <input className={field} type="password" name="password" required
              autoComplete={register ? 'new-password' : 'current-password'} minLength={15} maxLength={128} />
          </label>
          {register && <p className="text-sm">Use 3–40 English letters, numbers or underscores for your username and 15–128 characters for your password.</p>}
          <button className={primary} disabled={busy}>
            {busy ? 'Please wait…' : register ? 'Create account and sign in' : 'Sign in'}
          </button>
          <button type="button" className="w-full font-semibold underline underline-offset-4"
            disabled={busy} onClick={event => {
              event.currentTarget.form.reset()
              setError('')
              setRegister(!register)
            }}>
            {register ? 'Back to sign in' : 'Create a Kisan account'}
          </button>
        </form>
      )}
      {error && <p role="alert" className="mt-3 text-red-800">{error}</p>}
    </div>
  )
}
