import assert from 'node:assert/strict'
import test from 'node:test'
import { actions, bookingRequest, total } from './bookings.js'

const user = { id: 'farmer' }

test('permitted actions follow role and lifecycle', () => {
  assert.deepEqual(actions('vyapari', 'pending'), ['accept', 'reject'])
  assert.deepEqual(actions('vyapari', 'accepted'), ['ready'])
  assert.deepEqual(actions('vyapari', 'ready'), ['collect'])
  for (const status of ['pending', 'accepted', 'ready']) {
    assert.deepEqual(actions('kisan', status), ['cancel'])
  }
  for (const status of ['cancelled', 'rejected', 'collected']) {
    for (const role of ['vyapari', 'kisan']) assert.deepEqual(actions(role, status), [])
  }
})

test('review totals use paise and preserve unpriced stock', () => {
  assert.equal(total('0.10', 3), '₹0.30')
  assert.equal(total('1300.50', 4), '₹5,202.00')
  assert.equal(total(null, 2), 'Price not listed')
})

test('booking history requests carry the account expectation', async () => {
  await bookingRequest(user, undefined, undefined, (path, options) => {
    assert.equal(path, '/api/bookings')
    assert.equal(options.method, 'GET')
    assert.equal(options.cache, 'no-store')
    assert.equal(options.headers['X-URVI-Account'], user.id)
    return Response.json([])
  })
})

test('reservation and transition send confirmation in the body', async () => {
  for (const id of [undefined, 'booking']) {
    const data = id ? { action: 'cancel', expected_status: 'pending' } : { bags: 2, version: 4, item_id: 'pack' }
    await bookingRequest(user, data, id, (path, options) => {
      assert.equal(path, id ? '/api/bookings/booking' : '/api/bookings')
      assert.equal(options.method, id ? 'PATCH' : 'POST')
      assert.equal(options.headers['X-URVI-Request'], '1')
      assert.deepEqual(JSON.parse(options.body), { ...data, confirmed: true })
      return Response.json({})
    })
  }
})

test('stale and unauthorized changes fail visibly', async () => {
  await assert.rejects(bookingRequest(user, {}, 'id', () =>
    Response.json({ detail: 'Booking changed' }, { status: 409 })), /Booking changed/)
  await assert.rejects(bookingRequest(user, {}, 'id', () =>
    new Response(null, { status: 403 })), { cause: 'session' })
})
