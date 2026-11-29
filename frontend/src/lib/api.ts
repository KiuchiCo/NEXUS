/** Thin fetch wrapper: bearer token, JSON, readable errors. */
const TOKEN_KEY = 'nexus.token'

export const auth = {
  get token() { return localStorage.getItem(TOKEN_KEY) },
  set(token: string) { localStorage.setItem(TOKEN_KEY, token) },
  clear() {  // signing out also drops unsent chat drafts kept on this device
    localStorage.removeItem(TOKEN_KEY)
    Object.keys(localStorage).filter(k => k.startsWith('nexus.draft.')).forEach(k => localStorage.removeItem(k))
  },
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`
  let payload: BodyInit | undefined
  if (body instanceof FormData) payload = body
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  const res = await fetch(`/api${path}`, { method, headers, body: payload })
  if (res.status === 401 && !path.startsWith('/auth/')) {
    auth.clear()
    window.dispatchEvent(new Event('nexus:logout'))
  }
  if (!res.ok) {
    let msg = res.statusText
    try {
      const j = await res.json()
      msg = typeof j.detail === 'string' ? j.detail : Array.isArray(j.detail)
        ? j.detail.map((d: { loc?: string[]; msg: string }) => `${d.loc?.slice(1).join('.') ?? ''} ${d.msg}`.trim()).join('; ')
        : msg
    } catch { /* non-JSON error body */ }
    throw new ApiError(res.status, msg)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

export const api = {
  get: <T = any>(p: string, params?: Record<string, unknown>) => {
    const q = params ? Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')
      .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`).join('&') : ''
    return request<T>('GET', q ? `${p}?${q}` : p)
  },
  post: <T = any>(p: string, body?: unknown) => request<T>('POST', p, body ?? {}),
  patch: <T = any>(p: string, body: unknown) => request<T>('PATCH', p, body),
  put: <T = any>(p: string, body: unknown) => request<T>('PUT', p, body),
  del: <T = any>(p: string) => request<T>('DELETE', p),
}
