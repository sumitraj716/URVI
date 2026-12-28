import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { checkHealth } from './health.js'
import './style.css'

function App() {
  const [online, setOnline] = useState(null)

  async function refresh() {
    setOnline(null)
    setOnline(await checkHealth())
  }

  useEffect(() => { refresh() }, [])

  const checking = online === null
  const label = checking ? 'Checking API…' : online ? 'API connected' : 'API unavailable'

  return (
    <main className="grid min-h-dvh place-items-center bg-[#faf8ee] p-5 text-[#163f33]">
      <section className="w-full max-w-xl overflow-hidden rounded-3xl border border-black/10 bg-white shadow-xl shadow-green-950/5">
        <div className="bg-[#eaf1da] pt-12 text-center">
          <h1 className="text-6xl font-bold tracking-[0.1em]">URVI</h1>
          <p className="mt-3 px-4 font-serif text-xl italic">Intelligence rooted in the earth.</p>
          <svg viewBox="0 0 600 165" aria-hidden="true" className="mt-2 w-full">
            <circle cx="416" cy="80" r="55" fill="#f5b745" />
            <path fill="#adc483" d="M0 86 Q140 125 340 82 T600 50V165H0Z" />
            <path fill="#668e54" d="M0 48 Q190 52 440 165H0Z" />
            <path fill="#31694c" d="M600 64Q386 72 134 165H600Z" />
            <path fill="none" stroke="#98b365" strokeWidth="5"
              d="M0 76Q90 80 198 113M0 100Q75 102 156 125M0 125L96 137" />
            <path fill="#164933" d="M600 100Q380 127 295 165H600Z" />
          </svg>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4 p-6 sm:p-8">
          <div role="status" className="flex items-center gap-3 font-medium">
            <span className={`size-3 rounded-full ${checking ? 'bg-amber-400' : online ? 'bg-green-600' : 'bg-red-600'}`} />
            {label}
          </div>
          <button disabled={checking} onClick={refresh}
            className="cursor-pointer rounded-full bg-[#164933] px-5 py-3 text-sm font-semibold text-white hover:bg-green-900 disabled:opacity-50">
            Check again
          </button>
        </div>
      </section>
    </main>
  )
}

createRoot(document.getElementById('root')).render(<App />)
