import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode, useEffect } from 'react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App.tsx'
import { listUsers } from './api.ts'
import { AuthProvider, useAuth } from './auth.tsx'

let current: ReturnType<typeof useAuth>
function Probe() {
  const value = useAuth()
  useEffect(() => { current = value }, [value])
  return <output>{value.user?.email ?? 'Signed out'}</output>
}
function mount() { return render(<AuthProvider><Probe /></AuthProvider>) }
function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}
const identity = (email: string) => ({ id: 1, email, role: 'agent', is_active: true })
function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((yes) => { resolve = yes })
  return { promise, resolve }
}
function ordinaryFetch(token = 'new-token') {
  const mock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith('/auth/token')) return json({ access_token: token })
    if (url.endsWith('/auth/me')) {
      const authorization = new Headers(init?.headers).get('Authorization')
      return json(identity(authorization === 'Bearer old-token' ? 'old@example.com' : 'new@example.com'))
    }
    if (url.includes('/tickets?')) return json([])
    throw new Error('Unexpected request')
  })
  vi.stubGlobal('fetch', mock)
  return mock
}
const denied = () => { throw new DOMException('Storage denied', 'SecurityError') }

beforeEach(() => {
  sessionStorage.clear()
  window.history.pushState({}, '', '/')
  ordinaryFetch()
})
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

test('denied storage reads still show the sign-in page', () => {
  vi.spyOn(Storage.prototype, 'getItem').mockImplementation(denied)
  render(<App />)
  expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
})

test('successful login works in memory when storage writes fail', async () => {
  mount()
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(denied)
  await act(() => current.login('new@example.com', 'fictional-password'))
  await waitFor(() => expect(current.user?.email).toBe('new@example.com'))
  expect(current.token).toBe('new-token')
  expect(current.ready).toBe(true)
  expect(sessionStorage.getItem('ticket_triage_token')).toBeNull()
})

test('logout clears memory even when stored-token removal fails', async () => {
  sessionStorage.setItem('ticket_triage_token', 'old-token')
  mount()
  await waitFor(() => expect(current.user?.email).toBe('old@example.com'))
  vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(denied)
  act(() => current.logout())
  expect(current.token).toBeNull()
  expect(current.user).toBeNull()
  expect(current.ready).toBe(true)
  // Denied persistence cannot be described as deletion or server revocation.
  expect(sessionStorage.getItem('ticket_triage_token')).toBe('old-token')
})

test.each(['new-token', 'old-token'])('old-request 401 cannot clear a new login using %s', async (nextToken) => {
  const oldResponse = deferred<Response>()
  const ordinary = ordinaryFetch(nextToken)
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) =>
    url.endsWith('/users') ? oldResponse.promise : ordinary(url, init)))
  sessionStorage.setItem('ticket_triage_token', 'old-token')
  mount()
  await waitFor(() => expect(current.user?.email).toBe('old@example.com'))
  const oldRequest = listUsers(current.token!, current.logout).catch((error: unknown) => error)
  act(() => current.logout())
  await act(() => current.login('new@example.com', 'fictional-password'))
  await waitFor(() => expect(current.ready).toBe(true))
  await act(async () => {
    oldResponse.resolve(json({ detail: 'Old session expired' }, 401))
    await oldRequest
  })
  expect(current.token).toBe(nextToken)
  expect(current.user).not.toBeNull()
  expect(sessionStorage.getItem('ticket_triage_token')).toBe(nextToken)
})

test('a 401 for the current session still clears it when storage is blocked', async () => {
  sessionStorage.setItem('ticket_triage_token', 'old-token')
  mount()
  await waitFor(() => expect(current.ready).toBe(true))
  vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(denied)
  vi.stubGlobal('fetch', vi.fn(async () => json({ detail: 'Expired' }, 401)))
  await act(async () => {
    await expect(listUsers(current.token!, current.logout)).rejects.toThrow('Sign in again.')
  })
  expect(current.token).toBeNull()
  expect(current.user).toBeNull()
})

test('a late identity 401 from before logout cannot invalidate a newer login', async () => {
  const oldIdentity = deferred<Response>()
  const ordinary = globalThis.fetch
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith('/auth/me') && new Headers(init?.headers).get('Authorization') === 'Bearer old-token') {
      return oldIdentity.promise
    }
    return ordinary(url, init)
  }))
  sessionStorage.setItem('ticket_triage_token', 'old-token')
  mount()
  act(() => current.logout())
  await act(() => current.login('new@example.com', 'fictional-password'))
  await waitFor(() => expect(current.user?.email).toBe('new@example.com'))
  await act(async () => oldIdentity.resolve(json({ detail: 'Old session expired' }, 401)))
  expect(current.token).toBe('new-token')
  expect(current.user?.email).toBe('new@example.com')
})

test('logout cancels a login response that has not arrived yet', async () => {
  const login = deferred<Response>()
  const ordinary = globalThis.fetch
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) =>
    url.endsWith('/auth/token') ? login.promise : ordinary(url, init)))
  mount()
  let pending!: Promise<void>
  act(() => { pending = current.login('new@example.com', 'fictional-password') })
  act(() => current.logout())
  await act(async () => { login.resolve(json({ access_token: 'new-token' })); await pending })
  expect(current.token).toBeNull()
  expect(current.user).toBeNull()
  expect(sessionStorage.getItem('ticket_triage_token')).toBeNull()
})

test('an identity outage offers retry instead of showing unverified account controls', async () => {
  let checks = 0
  const ordinary = globalThis.fetch
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith('/auth/me') && ++checks === 1) return Promise.reject(new Error('Offline'))
    return ordinary(url, init)
  }))
  sessionStorage.setItem('ticket_triage_token', 'old-token')
  const user = userEvent.setup()
  render(<App />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not verify your session')
  expect(screen.queryByRole('heading', { name: 'Tickets' })).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Retry session check' }))
  expect(await screen.findByRole('heading', { name: 'Tickets' })).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('an abandoned login cannot overwrite a newer provider session in storage', async () => {
  const abandoned = deferred<Response>()
  const ordinary = globalThis.fetch
  let logins = 0
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith('/auth/token') && ++logins === 1) return abandoned.promise
    return ordinary(url, init)
  }))
  const first = mount()
  let pending!: Promise<void>
  act(() => { pending = current.login('old@example.com', 'fictional-password') })
  first.unmount()
  mount()
  await act(() => current.login('new@example.com', 'fictional-password'))
  await waitFor(() => expect(current.user?.email).toBe('new@example.com'))
  await act(async () => { abandoned.resolve(json({ access_token: 'old-token' })); await pending })
  expect(current.token).toBe('new-token')
  expect(sessionStorage.getItem('ticket_triage_token')).toBe('new-token')
})

test('StrictMode setup and cleanup keep the active session usable', async () => {
  sessionStorage.setItem('ticket_triage_token', 'old-token')
  render(<StrictMode><AuthProvider><Probe /></AuthProvider></StrictMode>)
  await waitFor(() => expect(current.user?.email).toBe('old@example.com'))
  expect(current.ready).toBe(true)
  act(() => current.logout())
  await act(() => current.login('new@example.com', 'fictional-password'))
  await waitFor(() => expect(current.user?.email).toBe('new@example.com'))
  expect(current.ready).toBe(true)
  expect(sessionStorage.getItem('ticket_triage_token')).toBe('new-token')
})
