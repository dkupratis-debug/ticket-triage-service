import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App.tsx'
import { routerBasename } from './basename.ts'
import type { Ticket, User } from './types.ts'

const agent: User = {
  id: 2,
  email: 'agent@example.com',
  role: 'agent',
  is_active: true,
}

const admin: User = { ...agent, id: 1, email: 'admin@example.com', role: 'admin' }

const tickets: Ticket[] = [
  {
    id: 1,
    title: 'Invoice shows the wrong tax',
    description: "April's invoice charges tax for the wrong state.",
    customer_email: 'jordan.lee@example.com',
    status: 'open',
    priority: 'normal',
    stated_priority: null,
    category: 'billing',
    triage_reason: 'Category billing. Priority normal.',
    triage_overridden: false,
    created_at: '2026-12-02T12:00:00Z',
    updated_at: '2026-12-02T12:00:00Z',
  },
  {
    id: 2,
    title: 'Cannot sign in',
    description: 'The sign-in page enters a login loop.',
    customer_email: 'alex.morgan@example.com',
    status: 'open',
    priority: 'high',
    stated_priority: 'urgent',
    category: 'account',
    triage_reason: 'Category account. Priority high.',
    triage_overridden: false,
    created_at: '2026-12-02T12:05:00Z',
    updated_at: '2026-12-02T12:05:00Z',
  },
]

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function installFetch(user: User, ticketRows: Ticket[] | 'unauthorized' = tickets) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      const path = String(url)
      if (path.endsWith('/auth/token') && init?.method === 'POST') {
        return json({ access_token: 'token-1', token_type: 'bearer' })
      }
      if (path.endsWith('/auth/me')) {
        return json(user)
      }
      const detail = path.match(/\/tickets\/(\d+)/)
      if (detail) {
        const found = tickets.find((ticket) => ticket.id === Number(detail[1]))
        return found ? json(found) : json({ detail: 'Ticket not found' }, 404)
      }
      if (path.includes('/tickets')) {
        if (ticketRows === 'unauthorized') {
          return json({ detail: 'Could not validate credentials' }, 401)
        }
        const parsed = new URL(path)
        let rows = ticketRows
        const status = parsed.searchParams.get('status')
        const category = parsed.searchParams.get('category')
        const priority = parsed.searchParams.get('priority')
        if (status) {
          rows = rows.filter((ticket) => ticket.status === status)
        }
        if (category) {
          rows = rows.filter((ticket) => ticket.category === category)
        }
        if (priority) {
          rows = rows.filter((ticket) => ticket.priority === priority)
        }
        const offset = Number(parsed.searchParams.get('offset') ?? '0')
        const limit = Number(parsed.searchParams.get('limit') ?? '20')
        return json(rows.slice(offset, offset + limit))
      }
      return json({ detail: 'not found' }, 404)
    }),
  )
}

afterEach(() => {
  cleanup()
})

beforeEach(() => {
  sessionStorage.clear()
  window.history.pushState({}, '', '/')
  vi.unstubAllGlobals()
})

test('the Pages base path is the router basename', () => {
  expect(routerBasename('/')).toBeUndefined()
  expect(routerBasename('/ticket-triage-service/')).toBe('/ticket-triage-service')
})

test('the sign-in link opens a keyboard-friendly walkthrough with local results', async () => {
  const fetchSpy = vi.fn()
  vi.stubGlobal('fetch', fetchSpy)
  const user = userEvent.setup()
  render(<App />)

  await user.click(await screen.findByRole('link', { name: 'Try the no-sign-in walkthrough' }))

  expect(window.location.search).toBe('?walkthrough=1')
  const result = screen.getByRole('status')
  expect(result).toHaveTextContent('1. Automated suggestion')
  expect(result).toHaveTextContent('Billing')
  expect(result).toHaveTextContent('Urgent')

  await user.tab()
  const action = screen.getByRole('button', { name: 'Apply agent correction' })
  expect(action).toHaveFocus()
  await user.keyboard('{Enter}')
  expect(result).toHaveTextContent('2. Agent correction')
  expect(result).toHaveTextContent('How-to')
  expect(result).toHaveTextContent('Low')
  expect(screen.getByRole('button', { name: 'Rerun triage' })).toHaveFocus()

  await user.keyboard('{Enter}')
  expect(result).toHaveTextContent('3. Rerun result')
  expect(result).toHaveTextContent('How-to')
  expect(result).toHaveTextContent('Low')

  await user.keyboard('{Enter}')
  expect(result).toHaveTextContent('1. Automated suggestion')
  expect(result).toHaveTextContent('Billing')
  expect(result).toHaveTextContent('Urgent')
  expect(fetchSpy).not.toHaveBeenCalled()
  expect(sessionStorage.getItem('ticket_triage_token')).toBeNull()
})

test('the direct walkthrough link leaves an existing session untouched', () => {
  const fetchSpy = vi.fn()
  vi.stubGlobal('fetch', fetchSpy)
  sessionStorage.setItem('ticket_triage_token', 'local-session')
  window.history.pushState({}, '', '/?walkthrough=1')
  render(<App />)

  expect(screen.getByRole('heading', { name: 'Ticket Triage walkthrough' })).toBeInTheDocument()
  expect(fetchSpy).not.toHaveBeenCalled()
  expect(sessionStorage.getItem('ticket_triage_token')).toBe('local-session')
})

test('signing in stores the token and shows the ticket list', async () => {
  installFetch(agent)
  const user = userEvent.setup()
  render(<App />)

  await user.type(screen.getByLabelText('Email'), 'agent@example.com')
  await user.type(screen.getByLabelText('Password'), 'dev-agent-password')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))

  expect(await screen.findByRole('heading', { name: 'Tickets' })).toBeInTheDocument()
  expect(sessionStorage.getItem('ticket_triage_token')).toBe('token-1')
  expect(screen.queryByRole('link', { name: 'Users' })).not.toBeInTheDocument()
})

test('an agent does not see close or the users list', async () => {
  sessionStorage.setItem('ticket_triage_token', 'token-1')
  installFetch(agent)
  const user = userEvent.setup()
  render(<App />)

  await user.click(await screen.findByRole('link', { name: 'Cannot sign in' }))

  expect(await screen.findByRole('heading', { name: 'Cannot sign in' })).toBeInTheDocument()
  expect(screen.getByText(/Category account/)).toBeInTheDocument()
  expect(screen.getByText('Stated priority').parentElement).toHaveTextContent('urgent')
  expect(screen.queryByRole('button', { name: 'Close ticket' })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Users' })).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Save override' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Run triage again' })).toBeInTheDocument()
})

test('an admin sees users and can close a ticket', async () => {
  sessionStorage.setItem('ticket_triage_token', 'token-1')
  installFetch(admin)
  const user = userEvent.setup()
  render(<App />)

  expect(await screen.findByRole('link', { name: 'Users' })).toBeInTheDocument()
  const ticket = await screen.findByRole('link', { name: 'Cannot sign in' })
  await user.click(ticket)
  expect(await screen.findByRole('button', { name: 'Close ticket' })).toBeInTheDocument()
})

test('category filter hides tickets that do not match', async () => {
  sessionStorage.setItem('ticket_triage_token', 'token-1')
  installFetch(agent)
  const user = userEvent.setup()
  render(<App />)

  expect(await screen.findByRole('link', { name: 'Cannot sign in' })).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText('Category'), 'billing')
  expect(screen.queryByRole('link', { name: 'Cannot sign in' })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Invoice shows the wrong tax' })).toBeInTheDocument()
})

test('a 401 clears the session and returns to sign in', async () => {
  sessionStorage.setItem('ticket_triage_token', 'stale-token')
  installFetch(agent, 'unauthorized')
  render(<App />)

  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
  expect(sessionStorage.getItem('ticket_triage_token')).toBeNull()
})
