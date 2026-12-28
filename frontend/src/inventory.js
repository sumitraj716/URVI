export function filterItems(items, search, filter) {
  const query = search.trim().toLowerCase()
  return items.filter(item => {
    if (Boolean(item.archived) !== (filter === 'archived')) return false
    if (filter === 'low' && !item.low_stock) return false
    return [item.name, item.shop_name, item.district, item.pin_code]
      .some(value => value?.toLowerCase().includes(query))
  })
}

export function prepareChange(action, item, values, profile) {
  const price_inr = values.price_inr || null
  const threshold = Number(values.threshold)
  if (action === 'create') {
    if (!values.name.trim()) throw new Error('Enter a fertilizer name.')
    return { name: values.name.trim(), bag_kg: values.bag_kg, bags: Number(values.bags), threshold, price_inr }
  }
  const edit = { action, version: item.version }
  if (action === 'settings') {
    return { ...edit, price_inr, threshold, shared_profile_version: values.share ? profile.version : null }
  }
  if (action === 'receive' || action === 'remove') {
    if (!values.reason.trim()) throw new Error('Enter a reason.')
    return { ...edit, bags: Number(values.bags), reason: values.reason.trim() }
  }
  return edit
}

export async function stockRequest(user, suffix = '', change, request = fetch) {
  const path = user.role === 'kisan' ? '/api/kisan/availability' : '/api/vyapari/inventory'
  const response = await request(path + suffix, {
    method: change ? (suffix ? 'PATCH' : 'POST') : 'GET',
    credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(10000),
    headers: { 'X-URVI-Account': user.id, 'X-URVI-Request': '1', 'Content-Type': 'application/json' },
    body: change && JSON.stringify({ ...change, confirmed: true }),
  })
  if ([401, 403].includes(response.status)) throw new Error('Session changed. Reload.', { cause: 'session' })
  if (response.status === 409) throw new Error((await response.json()).detail)
  if (!response.ok) throw new Error('Request failed. Check the details and refresh.')
  return response.json()
}
