// Run against the local development servers. No credentials or accounts needed.
import assert from 'node:assert/strict'

const base = 'http://127.0.0.1:5173'
for (const [origin, expected] of [[base, 422], ['http://127.0.0.1:5174', 403]]) {
  const response = await fetch(base + '/api/auth/login', {
    method: 'POST',
    headers: { Origin: origin, 'X-URVI-Request': '1', 'Content-Type': 'application/json' },
    body: '{}',
  })
  // Only the same-origin request should reach credential validation.
  assert.equal(response.status, expected, origin)
}
console.log('Proxy origin checks passed')
