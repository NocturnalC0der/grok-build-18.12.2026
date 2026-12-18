import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import type { Ticket } from '../types'

export function Tickets() {
  const [tickets, setTickets] = useState<Ticket[]>([])
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setTickets(await api.tickets())
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load tickets')
    }
  }, [])

  useEffect(() => {
    void load()
    const id = window.setInterval(() => void load(), 2000)
    return () => window.clearInterval(id)
  }, [load])

  async function decide(ticket: Ticket, approve: boolean) {
    setBusyId(ticket.id)
    try {
      await api.decide(ticket.id, approve, ticket.args_hash)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Decision failed')
    } finally {
      setBusyId(null)
    }
  }

  const waiting = tickets.filter((t) => t.state === 'waiting')
  const rest = tickets.filter((t) => t.state !== 'waiting')

  return (
    <div className="page">
      <h1>Tickets</h1>
      <p className="lede">
        Act tools wait here. Approve binds to the argument hash — changed args are refused.
      </p>
      {error ? <div className="flash" style={{ marginBottom: 12 }}>{error}</div> : null}

      <div className="stack">
        {waiting.length === 0 ? (
          <div className="empty card">
            <div className="row" style={{ justifyContent: 'center', gap: 8 }}>
              <span className="pulse" />
              <span>Listening for approvals…</span>
            </div>
          </div>
        ) : null}
        {waiting.map((ticket) => (
          <div className="card" key={ticket.id}>
            <div className="row">
              <span className="badge waiting">waiting</span>
              <span className="meta" style={{ textAlign: 'right' }}>
                {new Date(ticket.created * 1000).toLocaleTimeString()}
              </span>
            </div>
            <h2 style={{ marginTop: 10 }}>{ticket.summary_for_phone}</h2>
            <p className="mono" style={{ marginTop: 8 }}>
              {ticket.tool}
            </p>
            <div className="actions">
              <button
                className="primary"
                type="button"
                disabled={busyId === ticket.id}
                onClick={() => void decide(ticket, true)}
              >
                Approve
              </button>
              <button
                className="danger"
                type="button"
                disabled={busyId === ticket.id}
                onClick={() => void decide(ticket, false)}
              >
                Reject
              </button>
            </div>
          </div>
        ))}
      </div>

      {rest.length ? (
        <>
          <h2 style={{ margin: '22px 0 10px', fontSize: '0.95rem', color: 'var(--muted)' }}>
            Recent
          </h2>
          <div className="stack">
            {rest.map((ticket) => (
              <div className="card" key={ticket.id}>
                <div className="row">
                  <span className={`badge ${ticket.state}`}>{ticket.state}</span>
                  <span className="meta" style={{ textAlign: 'right' }}>
                    {ticket.tool}
                  </span>
                </div>
                <p style={{ marginTop: 8 }}>{ticket.summary_for_phone}</p>
              </div>
            ))}
          </div>
        </>
      ) : null}
    </div>
  )
}
