export async function request(path, { token, body, method = 'GET', signal } = {}) {
  const headers = { Accept: 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  if (body) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      signal,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Could not reach the server. Try again.')
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    const detail = data?.detail
    const message = Array.isArray(detail) ? detail.map((item) => item.msg).join(' ') : detail
    throw Object.assign(new Error(message || 'The server could not complete the request.'), {
      status: response.status,
    })
  }
  return data
}
