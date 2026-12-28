export async function checkHealth(request = fetch) {
  try {
    const response = await request('/api/health', {
      cache: 'no-store',
      signal: AbortSignal.timeout(5000),
    })
    if (!response.ok) return false
    const data = await response.json()
    return data.service === 'urvi-api' && data.status === 'ok'
  } catch {
    return false
  }
}
