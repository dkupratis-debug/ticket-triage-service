import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, createTicket } from '../api.ts'
import { useAuth } from '../auth.tsx'
import type { Priority, TicketStatus } from '../types.ts'
import { PRIORITIES, STATUSES, STATUS_LABELS } from '../types.ts'

export function NewTicketPage() {
  const { token, user, logout } = useAuth()
  const navigate = useNavigate()
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [email, setEmail] = useState('')
  const [status, setStatus] = useState<TicketStatus>('open')
  const [priority, setPriority] = useState<Priority | ''>('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const statuses = user?.role === 'admin' ? STATUSES : STATUSES.filter((item) => item !== 'closed')

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (token === null) {
      return
    }
    setPending(true)
    setError(null)
    try {
      const created = await createTicket(token, logout, {
        title,
        description,
        customer_email: email,
        status,
        ...(priority === '' ? {} : { priority }),
      })
      await navigate(`/tickets/${created.id}`)
    } catch (caught) {
      if (!(caught instanceof ApiError && caught.status === 401)) {
        setError(caught instanceof Error ? caught.message : 'Could not create the ticket.')
      }
    } finally {
      setPending(false)
    }
  }

  return (
    <section>
      <h1>New ticket</h1>
      <form className="stack" onSubmit={onSubmit}>
        <label>
          Title
          <input value={title} onChange={(event) => setTitle(event.target.value)} required />
        </label>
        <label>
          Description
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            required
            rows={5}
          />
        </label>
        <label>
          Customer email
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="customer@example.com"
            required
          />
        </label>
        <label>
          Status
          <select value={status} onChange={(event) => setStatus(event.target.value as TicketStatus)}>
            {statuses.map((item) => (
              <option key={item} value={item}>
                {STATUS_LABELS[item]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Stated priority
          <select
            value={priority}
            onChange={(event) => setPriority(event.target.value as Priority | '')}
          >
            <option value="">None — let the rules decide</option>
            {PRIORITIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        {error ? <p role="alert">{error}</p> : null}
        <button type="submit" disabled={pending}>
          {pending ? 'Creating…' : 'Create ticket'}
        </button>
      </form>
    </section>
  )
}
