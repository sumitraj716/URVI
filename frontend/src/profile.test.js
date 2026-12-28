import assert from 'node:assert/strict'
import test from 'node:test'
import { prepareDetails, profileRequest } from './profile.js'

const user = { id: 'test-id', role: 'kisan' }
const farm = {
  full_name: 'सीमा देवी', district: 'पटना', pin_code: '800001',
  village: 'बिहटा', main_crop: 'गेहूँ', area_acres: null,
}

test('trims farmer text, omits unrecognized fields and clears empty acreage', () => {
  const values = { ...farm, area_acres: '', main_crop: ' गेहूँ ', role: 'vyapari' }
  assert.deepEqual(prepareDetails('kisan', values), farm)
})

test('retailer fields are distinct and whitespace-only names fail', () => {
  const values = { ...farm, shop_name: 'Test', shop_address: 'Demo road' }
  const shop = prepareDetails('vyapari', values)
  assert.equal(shop.shop_address, 'Demo road')
  assert.equal('main_crop' in shop, false)
  assert.throws(() => prepareDetails('vyapari', { ...values, shop_name: ' ' }))
})

test('empty profile returns null and checks the expected account', async () => {
  const response = await profileRequest(user, undefined, (path, options) => {
    assert.equal(path, '/api/kisan/profile')
    assert.equal(options.method, 'GET')
    assert.equal(options.headers['X-URVI-Account'], user.id)
    assert.equal(options.cache, 'no-store')
    return Response.json(null)
  })
  assert.equal(response, null)
})

test('confirmed saves send version, account and write guard', async () => {
  const change = { confirmed: true, version: 1, details: farm }
  const result = await profileRequest(user, change, (path, options) => {
    assert.equal(options.method, 'PUT')
    assert.equal(options.headers['X-URVI-Request'], '1')
    assert.equal(options.headers['X-URVI-Account'], user.id)
    assert.deepEqual(JSON.parse(options.body), change)
    return Response.json({ version: 2, details: farm })
  })
  assert.equal(result.version, 2)
})

test('stale sessions and version conflicts require a refresh', async () => {
  for (const status of [401, 403, 409]) {
    await assert.rejects(profileRequest(user, {}, () => new Response(null, { status })),
      { cause: status === 409 ? 'conflict' : 'session' })
  }
})
