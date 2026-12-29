import test from 'node:test'
import assert from 'node:assert/strict'
import { gross, salesRequest } from './sales.js'

const user = { id: 'shop' }

test('report totals preserve paise beyond safe integer range', () => {
  assert.equal(gross('0.00'), '₹0.00')
  assert.equal(gross('99999999999999999.01'), '₹99,99,99,99,99,99,99,999.01')
})

test('report reads use the selected period and current account', async () => {
  await salesRequest(user, '7d', null, async (url, options) => {
    assert.equal(url, '/api/vyapari/sales?period=7d')
    assert.equal(options.method, 'GET')
    assert.equal(options.cache, 'no-store')
    assert.equal(options.headers['X-URVI-Account'], user.id)
    return Response.json({})
  })
})

test('walk-in sends reviewed version, confirmation and decimal price', async () => {
  const draft = { item_id: 'pack', version: 4, bags: 2, price_inr: '15.05' }
  await salesRequest(user, null, draft, async (url, options) => {
    assert.equal(url, '/api/vyapari/sales')
    assert.equal(options.method, 'POST')
    assert.equal(options.headers['X-URVI-Request'], '1')
    assert.deepEqual(JSON.parse(options.body), { ...draft, confirmed: true })
    return Response.json({}, { status: 201 })
  })
})

test('changed sessions and stale stock require fresh review', async () => {
  const call = status => salesRequest(user, null, {}, async () =>
    Response.json({ detail: 'Stock changed' }, { status }))
  await assert.rejects(call(403), /Session changed/)
  await assert.rejects(call(409), /Stock changed/)
})
