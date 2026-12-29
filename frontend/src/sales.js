export function gross(amount) {
  const [rupees, paise = ''] = amount.split('.')
  return '₹' + BigInt(rupees).toLocaleString('en-IN') + '.' + paise.padEnd(2, '0')
}

export async function salesRequest(user, period, sale, request = fetch) {
  const path = '/api/vyapari/sales' + (sale ? '' : '?period=' + encodeURIComponent(period))
  const response = await request(path, {
    method: sale ? 'POST' : 'GET',
    credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(10000),
    headers: { 'X-URVI-Account': user.id, 'X-URVI-Request': '1', 'Content-Type': 'application/json' },
    body: sale && JSON.stringify({ ...sale, confirmed: true }),
  })
  if ([401, 403].includes(response.status)) throw new Error('Session changed. Reload to continue.')
  if (response.status === 409) throw new Error((await response.json()).detail)
  if (response.status === 422) throw new Error('Check the quantity and price.')
  if (!response.ok) throw new Error('Request failed. Refresh sales before retrying.')
  return response.json()
}
