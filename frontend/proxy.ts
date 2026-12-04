import { ipAddress, next } from '@vercel/functions'

export default function proxy(request: Request) {
  const address = ipAddress(request)
  if (!address) {
    return Response.json({ detail: 'A verified client address is required.' }, { status: 403 })
  }

  const headers = new Headers(request.headers)
  headers.set('x-commonplace-client-ip', address)
  return next({ request: { headers } })
}
