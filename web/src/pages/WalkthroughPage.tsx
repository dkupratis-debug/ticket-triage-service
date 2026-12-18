import { useState } from 'react'
import { Link } from 'react-router'

const STEPS = [
  {
    title: '1. Automated suggestion',
    category: 'Billing',
    priority: 'Urgent',
    reason: 'The rules matched invoices and treated their disappearance as possible data loss.',
    action: 'Apply agent correction',
  },
  {
    title: '2. Agent correction',
    category: 'How-to',
    priority: 'Low',
    reason: 'The agent confirmed the invoices are available. The customer needs help finding them.',
    action: 'Rerun triage',
  },
  {
    title: '3. Rerun result',
    category: 'How-to',
    priority: 'Low',
    reason: 'The agent’s category and priority both survive the rerun.',
    action: 'Restart walkthrough',
  },
]

export function WalkthroughPage() {
  const [step, setStep] = useState(0)
  const current = STEPS[step]

  return (
    <main className="shell walkthrough">
      <header>
        <h1>Ticket Triage walkthrough</h1>
        <p className="muted">A fictional support ticket you can try entirely in your browser.</p>
      </header>
      <section className="card" aria-label="Fictional ticket">
        <h2>Missing invoices</h2>
        <p><q>All invoices disappeared from the account.</q></p>
      </section>
      <section className="card" aria-label="Triage result">
        <div role="status" aria-atomic="true">
          <h2>{current.title}</h2>
          <dl className="facts">
            <div>
              <dt>Category</dt>
              <dd>{current.category}</dd>
            </div>
            <div>
              <dt>Priority</dt>
              <dd>{current.priority}</dd>
            </div>
          </dl>
          <p>{current.reason}</p>
        </div>
        <button type="button" onClick={() => setStep((value) => (value + 1) % STEPS.length)}>
          {current.action}
        </button>
      </section>
      {step === STEPS.length - 1 && (
        <p>
          <a href="https://github.com/dkupratis-debug" rel="noreferrer">Follow Dave on GitHub</a>
          {' '}for more support tickets you can turn into regression tests.
        </p>
      )}
      <p><Link to="/login">Sign in to the live demo</Link></p>
    </main>
  )
}
