import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError, getTicket, retriageTicket, updateTicket } from '../api.ts'
import { useAuth } from '../auth.tsx'
import type { Category, Priority, Ticket } from '../types.ts'
import { CATEGORIES, PRIORITIES, STATUS_LABELS } from '../types.ts'

export function TicketDetailPage() {
  const { id } = useParams()
  const ticketId = Number(id)
  if (!id || !/^\d+$/.test(id) || !Number.isSafeInteger(ticketId) || ticketId < 1) {
    return <p>That ticket id is not valid.</p>
  }
  // A new URL starts fresh, including any in-flight save from the old ticket.
  return <TicketDetails key={ticketId} ticketId={ticketId} />
}

function TicketDetails({ ticketId }: { ticketId: number }) {
  const { token, user, logout } = useAuth()
  const [ticket, setTicket] = useState<Ticket | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [priority, setPriority] = useState<Priority>('normal')
  const [category, setCategory] = useState<Category>('other')
  const [pending, setPending] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (token === null) {
      return
    }
    let cancelled = false
    getTicket(token, logout, ticketId)
      .then((loaded) => {
        if (cancelled) {
          return
        }
        setTicket(loaded)
        if (loaded.priority) {
          setPriority(loaded.priority)
        }
        if (loaded.category) {
          setCategory(loaded.category)
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled && !(caught instanceof ApiError && caught.status === 401)) {
          setError(caught instanceof Error ? caught.message : 'Could not load the ticket.')
        }
      })
    return () => {
      cancelled = true
    }
  }, [token, logout, ticketId, attempt])

  async function saveOverride(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (token === null) {
      return
    }
    setPending(true)
    setError(null)
    try {
      const updated = await updateTicket(token, logout, ticketId, { priority, category })
      setTicket(updated)
    } catch (caught) {
      if (!(caught instanceof ApiError && caught.status === 401)) {
        setError(caught instanceof Error ? caught.message : 'Could not save the override.')
      }
    } finally {
      setPending(false)
    }
  }

  async function runTriage() {
    if (token === null) {
      return
    }
    setPending(true)
    setError(null)
    try {
      const updated = await retriageTicket(token, logout, ticketId)
      setTicket(updated)
      if (updated.priority) {
        setPriority(updated.priority)
      }
      if (updated.category) {
        setCategory(updated.category)
      }
    } catch (caught) {
      if (!(caught instanceof ApiError && caught.status === 401)) {
        setError(caught instanceof Error ? caught.message : 'Could not run triage.')
      }
    } finally {
      setPending(false)
    }
  }

  async function closeTicket() {
    if (token === null) {
      return
    }
    setPending(true)
    setError(null)
    try {
      setTicket(await updateTicket(token, logout, ticketId, { status: 'closed' }))
    } catch (caught) {
      if (!(caught instanceof ApiError && caught.status === 401)) {
        setError(caught instanceof Error ? caught.message : 'Could not close the ticket.')
      }
    } finally {
      setPending(false)
    }
  }

  return (
    <article>
      <p>
        <Link to="/">Back to tickets</Link>
      </p>
      {error ? <p role="alert">{error}</p> : null}
      {ticket === null && error === null ? <p className="muted" role="status">Loading ticket…</p> : null}
      {ticket === null && error !== null ? (
        <button type="button" onClick={() => { setError(null); setAttempt((value) => value + 1) }}>
          Retry loading ticket
        </button>
      ) : null}
      {ticket ? (
        <>
          <header className="page-head">
            <h1>{ticket.title}</h1>
            <span className="badge">{STATUS_LABELS[ticket.status]}</span>
          </header>
          <p>{ticket.description}</p>
          <dl className="facts">
            <div>
              <dt>Customer</dt>
              <dd>{ticket.customer_email}</dd>
            </div>
            <div>
              <dt>Category</dt>
              <dd>{ticket.category ?? '—'}</dd>
            </div>
            <div>
              <dt>Priority</dt>
              <dd>{ticket.priority ?? '—'}</dd>
            </div>
            <div>
              <dt>Stated priority</dt>
              <dd>{ticket.stated_priority ?? '—'}</dd>
            </div>
          </dl>
          <section className="card">
            <h2>Triage</h2>
            <p>{ticket.triage_reason ?? 'No triage reason yet.'}</p>
            {ticket.triage_overridden ? (
              <p className="muted">Manual override. Running triage again will not replace it.</p>
            ) : null}
            <form className="inline" onSubmit={saveOverride}>
              <label>
                Category
                <select
                  value={category}
                  disabled={pending}
                  onChange={(event) => setCategory(event.target.value as Category)}
                >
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
                  disabled={pending}
                  onChange={(event) => setPriority(event.target.value as Priority)}
                >
                  {PRIORITIES.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </label>
              <button type="submit" disabled={pending}>
                Save override
              </button>
              <button type="button" className="button-secondary" disabled={pending} onClick={runTriage}>
                Run triage again
              </button>
              {user?.role === 'admin' && ticket.status !== 'closed' ? (
                <button type="button" className="button-danger" disabled={pending} onClick={closeTicket}>
                  Close ticket
                </button>
              ) : null}
            </form>
          </section>
        </>
      ) : null}
    </article>
  )
}
