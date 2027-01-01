import assert from 'node:assert/strict'
import test from 'node:test'
import { farmerTurn, spokenReply, turnBody } from './kisan.js'

const user = { id: 'owner', role: 'kisan' }
const answer = { stage: 'answer', turn_id: 'one', answer: { intent: 'availability', listings: [{ id: 'pack' }] }, reply: 'खाद' }
const review = { stage: 'review', turn_id: 'two', draft: { review: { action: 'book' } }, reply: 'private' }

test('spoken approval stays plain text and cannot carry a decision or pickup code', () => {
  assert.deepEqual(turnBody(answer, { message: ' हाँ ', confirmed: true }), { turn_id: 'one', message: 'हाँ' })
  assert.throws(() => turnBody(answer, { decision: 'confirm' }))
  assert.throws(() => turnBody(review, { message: 'confirm' }))
  for (const message of ['', ' ', 'x'.repeat(501), 'code 123456abcdef']) {
    assert.throws(() => turnBody(null, { message }))
  }
})

test('only a separate decision sends the latest review id without any edits', () => {
  for (const decision of ['confirm', 'discard']) {
    assert.deepEqual(turnBody(review, { decision, bags: 99 }), { decision, turn_id: 'two' })
  }
  assert.throws(() => turnBody(null, { decision: 'discard' }))
  assert.throws(() => turnBody(review, { decision: 'yes' }))
})

test('only current listings or clarification choices can be selected', () => {
  assert.deepEqual(turnBody(answer, { target_id: 'pack' }), { turn_id: 'one', target_id: 'pack', action: 'book' })
  const choice = { stage: 'clarify', turn_id: 'three', draft: { choices: [{ id: 'order' }] } }
  assert.deepEqual(turnBody(choice, { target_id: 'order' }), { turn_id: 'three', target_id: 'order' })
  assert.throws(() => turnBody(choice, { target_id: 'pack' }))
})

test('playback excludes private answers, reviews and outcomes', () => {
  assert.equal(spokenReply(answer), answer.reply)
  assert.equal(spokenReply({ stage: 'clarify', reply: 'कितनी बोरी?' }), 'कितनी बोरी?')
  for (const intent of ['bookings', 'cancel', 'profile']) {
    const cue = spokenReply({ ...answer, reply: 'private', answer: { intent } })
    assert.equal(cue, 'जवाब स्क्रीन पर है। और क्या पूछना है?')
  }
  assert.equal(spokenReply(review), '')
  assert.equal(spokenReply({ stage: 'completed', reply: 'private' }), '')
})

test('turn is same-origin, account-bound and farmer-only', async () => {
  const request = async (url, options) => {
    assert.equal(url, '/api/kisan/agent/turn')
    assert.equal(options.credentials, 'same-origin')
    assert.equal(options.headers['X-URVI-Account'], user.id)
    assert.equal(options.headers['X-URVI-Request'], '1')
    assert.deepEqual(JSON.parse(options.body), { message: 'खाद' })
    return Response.json(answer)
  }
  assert.deepEqual(await farmerTurn(user, null, { message: 'खाद' }, undefined, request), answer)
  await assert.rejects(farmerTurn({ role: 'vyapari', id: 'shop' }, null, {}, undefined, request), /farmer/)
})

test('fail closed on stale, cross-account, malformed and failed replies', async () => {
  for (const status of [401, 403, 404, 409, 422, 503]) {
    await assert.rejects(farmerTurn(user, null, { message: 'hello' }, undefined,
      () => new Response('private', { status })), error => !error.message.includes('private'))
  }
  for (const data of [{}, { ...review, turn_id: null }, { ...review, draft: {} }]) {
    await assert.rejects(farmerTurn(user, null, { message: 'hello' }, undefined,
      () => Response.json(data)), /Unexpected/)
  }
})
