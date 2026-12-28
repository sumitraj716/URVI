export const labels = {
  accept: 'Accept', reject: 'Reject', cancel: 'Cancel booking',
  ready: 'Mark ready', collect: 'Confirm pickup',
}

export function actions(role, status) {
  if (role === 'kisan') return ['pending', 'accepted', 'ready'].includes(status) ? ['cancel'] : []
  if (role !== 'vyapari') return []
  if (status === 'pending') return ['accept', 'reject']
  if (status === 'accepted') return ['ready']
  if (status === 'ready') return ['collect']
  return []
}

export function total(price, bags) {
  if (price == null) return 'Price not listed'
  const paise = BigInt(Math.round(Number(price) * 100)) * BigInt(bags)
  return '₹' + (paise / 100n).toLocaleString('en-IN') + '.' + String(paise % 100n).padStart(2, '0')
}

export async function bookingRequest(user, data, id, request = fetch) {
  const response = await request('/api/bookings' + (id ? '/' + id : ''), {
    method: data ? (id ? 'PATCH' : 'POST') : 'GET',
    credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(10000),
    headers: { 'X-URVI-Account': user.id, 'X-URVI-Request': '1', 'Content-Type': 'application/json' },
    body: data && JSON.stringify({ ...data, confirmed: true }),
  })
  if (response.status === 401 || response.status === 403) {
    throw new Error('Session changed. Reload to continue.', { cause: 'session' })
  }
  if (response.status === 409) throw new Error((await response.json()).detail)
  if (response.status === 404) throw new Error('No longer available. Refresh and try again.')
  if (response.status === 422) throw new Error('Check your entries and try again.')
  if (!response.ok) throw new Error('Service unavailable. Refresh bookings before retrying.')
  return response.json()
}
