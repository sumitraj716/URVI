const messages = {
  401: 'Check your username and password.',
  403: 'Access denied. Reload and try again.',
  409: 'That username is unavailable.',
  422: 'Check the username and password requirements.',
  429: 'Too many attempts. Wait a minute and try again.',
}

export async function auth(action, credentials, request = fetch) {
  const read = action === 'me'
  const response = await request('/api/auth/' + action, {
    method: read ? 'GET' : 'POST',
    credentials: 'same-origin',
    cache: 'no-store',
    headers: read ? {} : { 'Content-Type': 'application/json', 'X-URVI-Request': '1' },
    body: credentials && JSON.stringify(credentials),
    signal: AbortSignal.timeout(10000),
  })
  if ((read && response.status === 401) || (action === 'logout' && response.status === 204)) {
    return null
  }
  if (!response.ok) throw new Error(messages[response.status] || 'Service unavailable. Try again.')
  const account = await response.json()
  if (!account.username || !['kisan', 'vyapari'].includes(account.role)) {
    throw new Error('Unexpected account response.')
  }
  return account
}
