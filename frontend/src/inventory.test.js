import assert from 'node:assert/strict'
import test from 'node:test'
import { filterItems, prepareChange, stockRequest } from './inventory.js'

const shop = { role: 'vyapari', id: 'owner' }
const pack = { name: 'DAP', bags: 3, version: 2, low_stock: true }

test('stock filters separate archived packs and low active balances', () => {
  const archived = { ...pack, archived: true }
  const items = [archived, pack, { name: 'Urea' }]
  assert.deepEqual(filterItems(items, ' dap ', 'active'), [pack])
  assert.deepEqual(filterItems(items, '', 'low'), [pack])
  assert.deepEqual(filterItems(items, '', 'archived'), [archived])
})

test('farmer search matches product, shop, district or PIN', () => {
  const items = [{ ...pack, shop_name: 'Demo Shop', district: 'पटना', pin_code: '800001' }]
  for (const q of ['dap', 'shop', 'पटना', '800001']) {
    assert.deepEqual(filterItems(items, q, 'active'), items)
  }
  assert.deepEqual(filterItems(items, 'NPK', 'active'), [])
})

test('opening balance uses whole bags, optional price and no sharing flag', () => {
  const data = prepareChange('create', null, {
    name: ' Urea ', bag_kg: '45', threshold: '0', bags: '12', share: 'on',
  })
  assert.deepEqual(data, { name: 'Urea', bag_kg: '45', threshold: 0, bags: 12, price_inr: null })
})

test('settings require opt-in and use the reviewed profile revision', () => {
  const settings = { threshold: '3', price_inr: '123.45' }
  const data = prepareChange('settings', pack, settings, null)
  assert.equal(data.shared_profile_version, null)
  assert.equal(data.price_inr, '123.45')
  const shared = prepareChange('settings', pack, { ...settings, share: 'on' }, { version: 4 })
  assert.equal(shared.shared_profile_version, 4)
})

test('adjustments send action and version, never an absolute replacement', () => {
  const data = prepareChange('remove', pack, { reason: ' Damage ', bags: '1' })
  assert.deepEqual(data, { action: 'remove', reason: 'Damage', bags: 1, version: 2 })
  assert.throws(() => prepareChange('receive', pack, { reason: ' ', bags: '1' }))
})

test('write requests include owner expectation, confirmation and origin guard', async () => {
  await stockRequest(shop, '/item', { action: 'archive', version: 2 }, (url, options) => {
    assert.equal(url, '/api/vyapari/inventory/item')
    assert.equal(options.method, 'PATCH')
    assert.equal(options.headers['X-URVI-Request'], '1')
    assert.equal(options.headers['X-URVI-Account'], shop.id)
    assert.equal(JSON.parse(options.body).confirmed, true)
    return Response.json({})
  })
})

test('conflicts and expired sessions are surfaced', async () => {
  await assert.rejects(stockRequest(shop, '', {}, () =>
    Response.json({ detail: 'Stock changed' }, { status: 409 })), /Stock changed/)
  await assert.rejects(stockRequest(shop, '', undefined, () =>
    new Response(null, { status: 401 })), { cause: 'session' })
})
