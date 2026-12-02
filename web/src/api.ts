import type { Category, Priority, Ticket, TicketStatus, User } from './types.ts'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export function apiBase(): string {
  const configured = import.meta.env.VITE_API_URL
  if (typeof configured === 'string' && configured.trim() !== '') {
    return configured.replace(/\/$/, '')
  }
  return 'http://localhost:8000'
}

export async function loginRequest(email: string, password: string): Promise<string> {
  const response = await fetch(`${apiBase()}/auth/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username: email, password }),
  })
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response))
  }
  const body = (await response.json()) as { access_token: string }
  return body.access_token
}

export function fetchMe(token: string, onUnauthorized: () => void): Promise<User> {
  return request<User>('/auth/me', token, { method: 'GET' }, onUnauthorized)
}

export const TICKET_PAGE_SIZE = 20

export function listTickets(
  token: string,
  onUnauthorized: () => void,
  filters: {
    status: TicketStatus | ''
    category: Category | ''
    priority: Priority | ''
    offset: number
  },
): Promise<Ticket[]> {
  const params = new URLSearchParams({
    limit: String(TICKET_PAGE_SIZE),
    offset: String(filters.offset),
  })
  if (filters.status !== '') {
    params.set('status', filters.status)
  }
  if (filters.category !== '') {
    params.set('category', filters.category)
  }
  if (filters.priority !== '') {
    params.set('priority', filters.priority)
  }
  return request<Ticket[]>(`/tickets?${params.toString()}`, token, { method: 'GET' }, onUnauthorized)
}

export function getTicket(
  token: string,
  onUnauthorized: () => void,
  id: number,
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}`, token, { method: 'GET' }, onUnauthorized)
}

export function createTicket(
  token: string,
  onUnauthorized: () => void,
  body: {
    title: string
    description: string
    customer_email: string
    status: TicketStatus
    priority?: Priority
  },
): Promise<Ticket> {
  return request<Ticket>(
    '/tickets',
    token,
    { method: 'POST', body: JSON.stringify(body) },
    onUnauthorized,
  )
}

export function updateTicket(
  token: string,
  onUnauthorized: () => void,
  id: number,
  body: { status?: TicketStatus; priority?: Priority; category?: Category },
): Promise<Ticket> {
  return request<Ticket>(
    `/tickets/${id}`,
    token,
    { method: 'PATCH', body: JSON.stringify(body) },
    onUnauthorized,
  )
}

export function retriageTicket(
  token: string,
  onUnauthorized: () => void,
  id: number,
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}/retriage`, token, { method: 'POST' }, onUnauthorized)
}

export function listUsers(token: string, onUnauthorized: () => void): Promise<User[]> {
  return request<User[]>('/users', token, { method: 'GET' }, onUnauthorized)
}

async function request<T>(
  path: string,
  token: string,
  init: RequestInit,
  onUnauthorized: () => void,
): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${token}`)
  if (init.body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }
  const response = await fetch(`${apiBase()}${path}`, { ...init, headers })
  if (response.status === 401) {
    onUnauthorized()
    throw new ApiError(401, 'Sign in again.')
  }
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response))
  }
  return (await response.json()) as T
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') {
      return body.detail
    }
  } catch {
    // The body was not JSON. Fall through to a status line.
  }
  return `Request failed (${response.status})`
}
