import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ApiError, listTickets } from '../api.ts'
import { useAuth } from '../auth.tsx'
import type { Category, Priority, Ticket, TicketStatus } from '../types.ts'
import { CATEGORIES, PRIORITIES, STATUSES, STATUS_LABELS } from '../types.ts'

export function TicketListPage() {
  const { token, logout } = useAuth()
  const [status, setStatus] = useState<TicketStatus | ''>('')
  const [category, setCategory] = useState<Category | ''>('')
  const [priority, setPriority] = useState<Priority | ''>('')
  const [tickets, setTickets] = useState<Ticket[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (token === null) {
      return
    }
    let cancelled = false
    listTickets(token, logout, status)
      .then((rows) => {
        if (!cancelled) {
          setTickets(rows)
          setError(null)
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled && !(caught instanceof ApiError && caught.status === 401)) {
          setError(caught instanceof Error ? caught.message : 'Could not load tickets.')
        }
      })
    return () => {
      cancelled = true
    }
  }, [token, logout, status])

  const visible = (tickets ?? []).filter((ticket) => {
    if (category !== '' && ticket.category !== category) {
      return false
    }
    if (priority !== '' && ticket.priority !== priority) {
      return false
    }
    return true
  })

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
            onChange={(event) => setStatus(event.target.value as TicketStatus | '')}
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
            onChange={(event) => setCategory(event.target.value as Category | '')}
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
            onChange={(event) => setPriority(event.target.value as Priority | '')}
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
      {error ? <p role="alert">{error}</p> : null}
      {tickets === null ? <p className="muted">Loading…</p> : null}
      {tickets !== null && visible.length === 0 ? <p>No tickets match these filters.</p> : null}
      {visible.length > 0 ? (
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
            {visible.map((ticket) => (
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
    </section>
  )
}
