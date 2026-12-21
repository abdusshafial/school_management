const apiOrigin = import.meta.env.VITE_API_ORIGIN?.trim().replace(/\/+$/, '')
const base = (apiOrigin || '') + '/api/v1/'
const signInMessage = 'Your session has ended. Sign in again.'
const listeners = new Set()
const tabChannel = typeof BroadcastChannel === 'function' ? new BroadcastChannel('school-desk-auth') : null
let accessToken = null
let refreshPromise = null
let csrfToken = null
let sessionVersion = 0

export class ApiError extends Error {
  constructor(status, data) {
    super(messageFor(data) || (status >= 500 ? 'The service is temporarily unavailable.' : 'The request failed.'))
    this.status = status
    this.code = data?.code
    this.data = data
  }
}

function messageFor(data) {
  if (typeof data === 'string') return data
  if (Array.isArray(data)) return data.map(messageFor).filter(Boolean).join(' ')
  if (!data || typeof data !== 'object') return ''
  if (typeof data.detail === 'string') return data.detail
  return Object.entries(data).map(([field, value]) => {
    const message = messageFor(value)
    return message ? (field === 'non_field_errors' ? message : field.replaceAll('_', ' ') + ' — ' + message) : ''
  }).filter(Boolean).join(' ')
}

export function subscribeToSessionEnd(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

function clearSession(broadcast = false) {
  sessionVersion += 1
  accessToken = null
  listeners.forEach(listener => listener())
  if (broadcast) tabChannel?.postMessage('logout')
}

tabChannel?.addEventListener('message', event => {
  if (event.data === 'logout' || event.data === 'signed-in') clearSession()
})

async function fetchJson(path, { body, headers, token, responseType, ...options } = {}) {
  const multipart = body instanceof FormData
  let response
  try {
    response = await fetch(base + path, {
      ...options,
      credentials: apiOrigin ? 'include' : 'same-origin',
      headers: {
        Accept: 'application/json',
        ...(body === undefined || multipart ? {} : { 'Content-Type': 'application/json' }),
        ...(token ? { Authorization: 'Bearer ' + token } : {}),
        ...headers,
      },
      body: multipart ? body : JSON.stringify(body),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError(0, { detail: 'Could not connect. Check your connection and try again.' })
  }
  if (response.ok && responseType === 'blob') return response.blob()
  let data = null
  if (response.headers.get('content-type')?.includes('application/json')) {
    try {
      data = await response.json()
    } catch (error) {
      if (error.name === 'AbortError') throw error
      if (response.ok) throw new ApiError(response.status, { detail: 'The service returned an invalid response. Please try again.' })
    }
  }
  if (!response.ok) throw new ApiError(response.status, data)
  return data
}

async function protectedAuthPost(path, body) {
  for (let attempt = 0; attempt < 2; attempt++) {
    csrfToken ||= (await fetchJson('auth/csrf/')).csrfToken
    try {
      return await fetchJson(path, { method: 'POST', body, headers: { 'X-CSRFToken': csrfToken } })
    } catch (error) {
      if (attempt || error.code !== 'csrf_failed') throw error
      csrfToken = null
    }
  }
}

function withBrowserAuthLock(operation) {
  return navigator.locks ? navigator.locks.request('school-desk-session', operation) : operation()
}

export function refreshAccess() {
  if (refreshPromise) return refreshPromise
  const version = sessionVersion
  refreshPromise = withBrowserAuthLock(async () => {
    if (version !== sessionVersion) throw new ApiError(401, { detail: signInMessage })
    try {
      const { access } = await protectedAuthPost('auth/refresh/')
      if (version !== sessionVersion) throw new ApiError(401, { detail: signInMessage })
      accessToken = access
      return access
    } catch (error) {
      if (error.status === 401 && version === sessionVersion) clearSession()
      throw error
    }
  }).finally(() => { refreshPromise = null })
  return refreshPromise
}

export async function login(credentials) {
  return withBrowserAuthLock(async () => {
    const { access } = await protectedAuthPost('auth/login/', credentials)
    sessionVersion += 1
    accessToken = access
    tabChannel?.postMessage('signed-in')
  })
}

export function logout() {
  return withBrowserAuthLock(async () => {
    await protectedAuthPost('auth/logout/')
    clearSession(true)
  })
}

export async function apiRequest(path, options) {
  const token = accessToken
  const version = sessionVersion
  try {
    const data = await fetchJson(path, { ...options, token })
    if (version !== sessionVersion) throw new ApiError(401, { detail: signInMessage })
    return data
  } catch (error) {
    if (error.status !== 401 || !token || version !== sessionVersion) throw error
    const renewed = accessToken === token ? await refreshAccess() : accessToken
    if (!renewed || version !== sessionVersion) throw new ApiError(401, { detail: signInMessage })
    const data = await fetchJson(path, { ...options, token: renewed })
    if (version !== sessionVersion) throw new ApiError(401, { detail: signInMessage })
    return data
  }
}

export function listRecords(path, query = {}, signal) {
  const params = new URLSearchParams(Object.entries(query).filter(([, value]) => value !== '' && value != null))
  const suffix = params.toString()
  return apiRequest(path + (suffix ? '?' + suffix : ''), { signal })
}

export async function listAllRecords(path, query, signal) {
  const records = []
  let page = 1
  while (true) {
    const data = await listRecords(path, { ...query, page, page_size: 100 }, signal)
    records.push(...data.results)
    if (!data.next) return records
    page += 1
  }
}
