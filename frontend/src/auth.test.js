import assert from 'node:assert/strict'
import test from 'node:test'
import { auth } from './auth.js'

test('signed-out session is distinct from a failed login', async () => {
  const unauthorized = () => new Response(null, { status: 401 })
  assert.equal(await auth('me', undefined, unauthorized), null)
  await assert.rejects(auth('login', {}, unauthorized), /username and password/)
})

test('sign-in sends a same-origin POST and accepts both roles', async () => {
  for (const role of ['kisan', 'vyapari']) {
    const data = { username: 'example' }
    const account = await auth('login', data, (path, options) => {
      assert.equal(path, '/api/auth/login')
      assert.equal(options.credentials, 'same-origin')
      assert.equal(options.method, 'POST')
      assert.equal(options.headers['X-URVI-Request'], '1')
      assert.deepEqual(JSON.parse(options.body), data)
      return Response.json({ username: data.username, role })
    })
    assert.equal(account.role, role)
  }
})

test('logout expects an empty success response', async () => {
  assert.equal(await auth('logout', undefined, () => new Response(null, { status: 204 })), null)
})

test('invalid identities and unavailable services are rejected', async () => {
  await assert.rejects(auth('me', undefined, () => Response.json({ username: 'x', role: 'other' })))
  await assert.rejects(auth('me', undefined, () => new Response(null, { status: 503 })))
})
