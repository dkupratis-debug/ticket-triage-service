import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { ApiError, listTickets, TICKET_PAGE_SIZE } from '../api.ts'
import { useAuth } from '../auth.tsx'
import type { Category, Priority, Ticket, TicketStatus } from '../types.ts'
import { CATEGORIES, PRIORITIES, STATUSES, STATUS_LABELS } from '../types.ts'

export function TicketListPage() {
  const { token, logout } = useAuth()
  const [status, setStatus] = useState<TicketStatus | ''>('')
  const [category, setCategory] = useState<Category | ''>('')
  const [priority, setPriority] = useState<Priority | ''>('')
  const [offset, setOffset] = useState(0)
  const [attempt, setAttempt] = useState(0)
  const query = useMemo(
    () => ({ token, status, category, priority, offset, attempt }),
    [token, status, category, priority, offset, attempt],
  )
  const [result, setResult] = useState<{
    query: typeof query
    tickets: Ticket[] | null
    error: string | null
  } | null>(null)
  // Rows belong to the exact query that loaded them. Changed filters and
  // pages must not relabel a previous response while the next one is pending.
  const current = result?.query === query ? result : null
  const tickets = current?.tickets ?? null
  const error = current?.error ?? null
  const loading = current === null

  useEffect(() => {
    if (query.token === null) {
      return
    }
    let cancelled = false
    listTickets(query.token, logout, query)
      .then((rows) => {
        if (!cancelled) {
          setResult({ query, tickets: rows, error: null })
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled && !(caught instanceof ApiError && caught.status === 401)) {
          setResult({
            query, tickets: null,
            error: caught instanceof Error ? caught.message : 'Could not load tickets.',
          })
        }
      })
    return () => {
      cancelled = true
    }
  }, [query, logout])

  return (
    <section>
      <header className="page-head">
        <h1>Tickets</h1>
        <Link className="button" to="/tickets/new">
          New ticket
        </Link>
      </header>
      <div className="filters">
        <label>
          Status
          <select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as TicketStatus | '')
              setOffset(0)
            }}
          >
            <option value="">Any</option>
            {STATUSES.map((item) => (
              <option key={item} value={item}>
                {STATUS_LABELS[item]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Category
          <select
            value={category}
            onChange={(event) => {
              setCategory(event.target.value as Category | '')
              setOffset(0)
            }}
          >
            <option value="">Any</option>
            {CATEGORIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label>
          Priority
          <select
            value={priority}
            onChange={(event) => {
              setPriority(event.target.value as Priority | '')
              setOffset(0)
            }}
          >
            <option value="">Any</option>
            {PRIORITIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error ? (
        <div>
          <p role="alert">{error}</p>
          <button type="button" onClick={() => setAttempt((value) => value + 1)}>
            Retry loading tickets
          </button>
        </div>
      ) : null}
      {loading ? <p className="muted" role="status">Loading tickets…</p> : null}
      {tickets !== null && tickets.length === 0 ? <p>No tickets match these filters.</p> : null}
      {tickets !== null && tickets.length > 0 ? (
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Status</th>
              <th>Category</th>
              <th>Priority</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((ticket) => (
              <tr key={ticket.id}>
                <td>
                  <Link to={`/tickets/${ticket.id}`}>{ticket.title}</Link>
                </td>
                <td>{STATUS_LABELS[ticket.status]}</td>
                <td>{ticket.category ?? '—'}</td>
                <td>
                  {ticket.priority ? <span className={`badge badge-${ticket.priority}`}>{ticket.priority}</span> : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      <div className="pager">
        <button
          type="button"
          disabled={offset === 0 || loading}
          onClick={() => setOffset((current) => Math.max(0, current - TICKET_PAGE_SIZE))}
        >
          Previous
        </button>
        <button
          type="button"
          disabled={tickets === null || tickets.length < TICKET_PAGE_SIZE}
          onClick={() => setOffset((current) => current + TICKET_PAGE_SIZE)}
        >
          Next
        </button>
      </div>
    </section>
  )
}
