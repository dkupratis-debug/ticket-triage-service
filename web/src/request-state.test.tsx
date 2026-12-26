import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { AppRoutes } from './App.tsx'
import type { Ticket, User } from './types.ts'

const agent: User = { id: 2, email: 'agent@example.com', role: 'agent', is_active: true }
const first: Ticket = {
  id: 1, title: 'Invoice investigation', description: 'Fictional billing example.',
  customer_email: 'customer@example.com', status: 'open', priority: 'normal',
  stated_priority: null, category: 'billing', triage_reason: 'Category billing.',
  triage_overridden: false, created_at: '2026-12-02T12:00:00Z', updated_at: '2026-12-02T12:00:00Z',
}
const second: Ticket = { ...first, id: 2, title: 'Account investigation', category: 'account' }

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason: Error) => void
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no })
  return { promise, resolve, reject }
}

function installFetch(handler: (url: URL, init?: RequestInit) => Promise<Response>) {
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    const parsed = new URL(String(url))
    if (parsed.pathname === '/auth/me') return Promise.resolve(json(agent))
    return handler(parsed, init)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderPage(path = '/') {
  return render(<MemoryRouter initialEntries={[path]}>
    <nav aria-label="Test navigation">
      <Link to="/tickets/1">Open first ticket</Link>
      <Link to="/tickets/2">Open second ticket</Link>
      <Link to="/tickets/999">Open missing ticket</Link>
    </nav>
    <AppRoutes />
  </MemoryRouter>)
}

beforeEach(() => {
  sessionStorage.clear()
  sessionStorage.setItem('ticket_triage_token', 'test-token')
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks() })

test('new filters hide previous rows while loading and after a failed request', async () => {
  const next = deferred<Response>()
  installFetch(async (url) => url.searchParams.has('category') ? next.promise : json([first]))
  const user = userEvent.setup()
  renderPage()
  expect(await screen.findByRole('link', { name: first.title })).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText('Category'), 'account')
  expect(screen.queryByRole('link', { name: first.title })).not.toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent('Loading tickets')
  await act(async () => next.reject(new Error('Offline')))
  expect(await screen.findByRole('alert')).toHaveTextContent('Offline')
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: first.title })).not.toBeInTheDocument()
  expect(screen.queryByText('No tickets match these filters.')).not.toBeInTheDocument()
})

test('a failed filter can retry without changing the selected filters', async () => {
  let attempts = 0
  installFetch(async (url) => {
    if (!url.searchParams.has('category')) return json([first])
    attempts += 1
    if (attempts === 1) throw new Error('Temporary outage')
    expect(url.searchParams.get('category')).toBe('account')
    return json([second])
  })
  const user = userEvent.setup()
  renderPage()
  await screen.findByRole('link', { name: first.title })
  await user.selectOptions(screen.getByLabelText('Category'), 'account')
  await user.click(await screen.findByRole('button', { name: 'Retry loading tickets' }))
  expect(await screen.findByRole('link', { name: second.title })).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(screen.getByLabelText('Category')).toHaveValue('account')
})

test('page navigation is disabled while the next page is pending', async () => {
  const next = deferred<Response>()
  const fetchMock = installFetch(async (url) => url.searchParams.get('offset') === '0'
    ? json(Array.from({ length: 20 }, (_, i) => ({ ...first, id: i + 1, title: `Ticket ${i + 1}` })))
    : next.promise)
  const user = userEvent.setup()
  renderPage()
  await screen.findByRole('link', { name: 'Ticket 20' })
  await user.click(screen.getByRole('button', { name: 'Next' }))
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
  expect(screen.queryByRole('link', { name: 'Ticket 20' })).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Next' }))
  expect(fetchMock.mock.calls.some(([url]) => String(url).includes('offset=40'))).toBe(false)
  await act(async () => next.resolve(json([])))
  expect(await screen.findByText('No tickets match these filters.')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Previous' })).toBeEnabled()
})

test('a late response for an older filter cannot replace the current result', async () => {
  const billing = deferred<Response>()
  installFetch(async (url) => url.searchParams.get('category') === 'billing'
    ? billing.promise : json(url.searchParams.get('category') === 'account' ? [second] : [first]))
  const user = userEvent.setup()
  renderPage()
  await screen.findByRole('link', { name: first.title })
  await user.selectOptions(screen.getByLabelText('Category'), 'billing')
  await user.selectOptions(screen.getByLabelText('Category'), 'account')
  await screen.findByRole('link', { name: second.title })
  await act(async () => billing.resolve(json([first])))
  expect(screen.getByRole('link', { name: second.title })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: first.title })).not.toBeInTheDocument()
})

test('a failed next page still allows returning to the previous page', async () => {
  installFetch(async (url) => {
    if (url.searchParams.get('offset') !== '0') throw new Error('Page unavailable')
    return json(Array.from({ length: 20 }, (_, i) => ({ ...first, id: i + 1, title: `Ticket ${i + 1}` })))
  })
  const user = userEvent.setup()
  renderPage()
  await screen.findByRole('link', { name: 'Ticket 20' })
  await user.click(screen.getByRole('button', { name: 'Next' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Page unavailable')
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
  await user.click(screen.getByRole('button', { name: 'Previous' }))
  expect(await screen.findByRole('link', { name: 'Ticket 20' })).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('navigating between detail URLs hides the previous ticket and its actions', async () => {
  const next = deferred<Response>()
  installFetch(async (url) => url.pathname === '/tickets/1' ? json(first) : next.promise)
  const user = userEvent.setup()
  renderPage('/tickets/1')
  await screen.findByRole('heading', { name: first.title })
  await user.click(screen.getByRole('link', { name: 'Open second ticket' }))
  expect(screen.queryByRole('heading', { name: first.title })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Save override' })).not.toBeInTheDocument()
  await act(async () => next.resolve(json(second)))
  expect(await screen.findByRole('heading', { name: second.title })).toBeInTheDocument()
})

test('a missing ticket shows an error without a perpetual loading message', async () => {
  installFetch(async () => json({ detail: 'Ticket not found' }, 404))
  renderPage('/tickets/999')
  expect(await screen.findByRole('alert')).toHaveTextContent('Ticket not found')
  expect(screen.queryByText(/Loading/)).not.toBeInTheDocument()
})

test('a save completed after changing tickets cannot overwrite the new ticket', async () => {
  const save = deferred<Response>()
  installFetch(async (url, init) => {
    if (init?.method === 'PATCH') return save.promise
    return json(url.pathname === '/tickets/1' ? first : second)
  })
  const user = userEvent.setup()
  renderPage('/tickets/1')
  await screen.findByRole('heading', { name: first.title })
  await user.click(screen.getByRole('button', { name: 'Save override' }))
  expect(screen.getByLabelText('Category')).toBeDisabled()
  expect(screen.getByLabelText('Priority')).toBeDisabled()
  await user.click(screen.getByRole('link', { name: 'Open second ticket' }))
  await screen.findByRole('heading', { name: second.title })
  await act(async () => save.resolve(json({ ...first, triage_overridden: true })))
  expect(screen.getByRole('heading', { name: second.title })).toBeInTheDocument()
  expect(screen.queryByRole('heading', { name: first.title })).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Save override' })).toBeEnabled()
  expect(screen.getByLabelText('Category')).toBeEnabled()
  expect(screen.getByLabelText('Priority')).toBeEnabled()
})

test('a failed detail load can retry successfully', async () => {
  let attempts = 0
  installFetch(async () => {
    attempts += 1
    if (attempts === 1) throw new Error('Temporary outage')
    return json(first)
  })
  const user = userEvent.setup()
  renderPage('/tickets/1')
  await user.click(await screen.findByRole('button', { name: 'Retry loading ticket' }))
  expect(await screen.findByRole('heading', { name: first.title })).toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('invalid ticket IDs do not send requests for another numeric ID', async () => {
  const fetchMock = installFetch(async () => json(first))
  renderPage('/tickets/1e2')
  await waitFor(() => expect(screen.getByText('That ticket id is not valid.')).toBeInTheDocument())
  expect(fetchMock.mock.calls.filter(([url]) => String(url).includes('/tickets/'))).toHaveLength(0)
})
