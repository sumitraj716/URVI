import assert from 'node:assert/strict'
import test from 'node:test'
import { checkHealth } from './health.js'

test('checks the URVI endpoint and accepts a healthy response', async () => {
  let path
  const ok = await checkHealth(url => {
    path = url
    return Response.json({ service: 'urvi-api', status: 'ok' })
  })
  assert.equal(path, '/api/health')
  assert.equal(ok, true)
})

for (const [name, request] of [
  ['network failure', () => Promise.reject(new TypeError('offline'))],
  ['timeout', () => Promise.reject(new DOMException('timeout', 'TimeoutError'))],
  ['HTTP error', () => Response.json({ service: 'urvi-api', status: 'ok' }, { status: 503 })],
  ['invalid JSON', () => new Response('<html>')],
  ['different service', () => Response.json({ service: 'other', status: 'ok' })],
  ['unhealthy API', () => Response.json({ service: 'urvi-api', status: 'down' })],
]) {
  test('rejects ' + name, async () => {
    assert.equal(await checkHealth(request), false)
  })
}
