const stages = ['answer', 'clarify', 'review', 'completed', 'discarded']

export function turnBody(turn, input) {
  const previous = turn?.turn_id ? { turn_id: turn.turn_id } : {}
  if (input.decision) {
    if (!previous.turn_id || !['confirm', 'discard'].includes(input.decision) ||
        (input.decision === 'confirm' && turn.stage !== 'review')) {
      throw new Error('Review the request first.')
    }
    return { ...previous, decision: input.decision }
  }
  if (turn?.stage === 'review') throw new Error('Confirm or discard the review first.')
  if (input.target_id) {
    if (turn?.stage === 'answer' && turn.answer.listings?.some(item => item.id === input.target_id)) {
      return { ...previous, action: 'book', target_id: input.target_id }
    }
    if (!turn?.draft?.choices?.some(item => item.id === input.target_id)) {
      throw new Error('Choose a listed option.')
    }
    return { ...previous, target_id: input.target_id }
  }
  const message = input.message?.trim()
  if (!message || message.length > 500 || /(^|[^a-z0-9])[a-f0-9]{12}(?![a-z0-9])/i.test(message)) {
    throw new Error('Check your message. Keep pickup codes in Bookings.')
  }
  return { ...previous, message }
}

export async function farmerTurn(user, turn, input, signal, request = fetch) {
  if (user.role !== 'kisan' || !user.id) throw new Error('Sign in as a farmer.')
  const body = turnBody(turn, input)
  const response = await request('/api/kisan/agent/turn', {
    method: 'POST', credentials: 'same-origin', cache: 'no-store', signal,
    headers: { 'Content-Type': 'application/json', 'X-URVI-Account': user.id, 'X-URVI-Request': '1' },
    body: JSON.stringify(body),
  })
  if ([401, 403].includes(response.status)) throw new Error('Session changed. Reload to continue.', { cause: 'session' })
  if ([404, 409].includes(response.status)) throw new Error('Request expired or unavailable. Check Bookings and start again.', { cause: 'stale' })
  if (response.status === 422) throw new Error('Please check the product and quantity and try again.')
  if (!response.ok) throw new Error('URVI is unavailable. Please try again later.')
  const next = await response.json()
  if (!stages.includes(next?.stage) || typeof next.reply !== 'string' ||
      (['answer', 'clarify', 'review'].includes(next.stage) && !next.turn_id) ||
      (next.stage === 'review' && (!['book', 'cancel'].includes(next.draft?.review?.action) ||
        !next.draft.review.target?.id || !Number.isInteger(next.draft.review.bags)))) {
    throw new Error('Unexpected reply. Check Bookings before retrying.')
  }
  return next
}

// Only public availability, guidance and clarification can leave the browser for speech.
export function spokenReply(turn) {
  // A constant cue keeps voice follow-ups open without synthesizing any private text.
  if (turn?.stage === 'answer' && ['profile', 'bookings', 'cancel'].includes(turn.answer?.intent)) {
    return 'जवाब स्क्रीन पर है। और क्या पूछना है?'
  }
  if (turn?.stage === 'clarify' || (turn?.stage === 'answer' &&
      ['availability', 'book', 'help'].includes(turn.answer?.intent))) {
    return turn.reply.length <= 500 ? turn.reply : ''
  }
  return ''
}
