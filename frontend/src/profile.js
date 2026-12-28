const name = { key: 'full_name', label: 'Full name', maxLength: 100 }
const location = [
  { key: 'district', label: 'District', maxLength: 80 },
  { key: 'pin_code', label: 'PIN code', inputMode: 'numeric', maxLength: 6,
    pattern: '[1-9][0-9]{5}', title: 'Six digits, starting with 1–9' },
]

export const fields = {
  kisan: [
    name,
    { key: 'village', label: 'Village', maxLength: 100 },
    ...location,
    { key: 'main_crop', label: 'Main crop', maxLength: 80 },
    { key: 'area_acres', label: 'Acres (optional)', type: 'number', inputMode: 'decimal',
      step: '0.001', min: '0.001', max: '9999999.999', optional: true },
  ],
  vyapari: [
    name,
    { key: 'shop_name', label: 'Shop name', maxLength: 120 },
    { key: 'shop_address', label: 'Shop address', maxLength: 240 },
    ...location,
  ],
}

export function prepareDetails(role, values) {
  return Object.fromEntries(fields[role].map(({ key, optional }) => {
    const value = values[key]?.trim()
    if (!value && !optional) throw new Error('Please fill in all required fields.')
    return [key, value || null]
  }))
}

export async function profileRequest(user, change, request = fetch) {
  const response = await request('/api/' + user.role + '/profile', {
    method: change ? 'PUT' : 'GET',
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {
      'X-URVI-Account': user.id,
      ...(change && { 'X-URVI-Request': '1', 'Content-Type': 'application/json' }),
    },
    body: change && JSON.stringify(change),
    signal: AbortSignal.timeout(10000),
  })
  if (response.status === 401 || response.status === 403) {
    throw new Error('Session changed. Reload to continue.', { cause: 'session' })
  }
  if (response.status === 409) {
    throw new Error('A newer profile exists. Reload before editing.', { cause: 'conflict' })
  }
  if (!response.ok) throw new Error('Could not access your profile. Check the details and retry.')
  const result = await response.json()
  if (!change && result === null) return null
  if (!result?.details || !Number.isInteger(result.version)) throw new Error('Invalid profile response.')
  return result
}
