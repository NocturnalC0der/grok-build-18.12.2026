import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import type { Ticket } from '../types'

const APPS: Record<string, string> = { shop: 'Shop', oebb: 'ÖBB', echo: 'Test' }

// "shop_checkout" -> "Shop: checkout", "oebb_prepare_checkout" -> "ÖBB: prepare checkout"
function title(tool: string) {
  const [app, ...rest] = tool.split('_')
  return APPS[app] ? `${APPS[app]}: ${rest.join(' ')}` : tool.replace(/_/g, ' ')
}

// "shop · shop_checkout · cart=cart_1 addr=Home card=Visa •••• 4242" -> ["cart: cart_1", "addr: Home", "card: Visa •••• 4242"]
function details(summary: string) {
  const args = summary.split(' · ').slice(2).join(' · ')
  return args
    .split(/\s(?=[a-z_]+=)/)
    .filter(Boolean)
    .map((part) => part.replace('=', ': '))
}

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
      <h1>Tickets{waiting.length ? ` (${waiting.length})` : ''}</h1>
      <p className="lede">
        Agents wait here before they buy or book anything.
      </p>
      {error ? <div className="flash" style={{ marginBottom: 12 }}>{error}</div> : null}

      <div className="stack">
        {waiting.length === 0 ? (
          <div className="empty card">
            <div className="row" style={{ justifyContent: 'center', gap: 8 }}>
              <span className="pulse" aria-hidden="true" />
              <span>Nothing to approve right now. New requests appear here by themselves.</span>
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
            <h2 style={{ marginTop: 10 }}>{title(ticket.tool)}</h2>
            <ul className="facts">
              {details(ticket.summary_for_phone).map((d) => (
                <li key={d}>{d}</li>
              ))}
            </ul>
            <div className="actions">
              <button
                className="primary"
                type="button"
                disabled={busyId === ticket.id}
                onClick={() => void decide(ticket, true)}
              >
                {busyId === ticket.id ? 'Approving…' : 'Approve'}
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
          <h2 style={{ margin: '28px 0 10px', fontSize: '0.9rem', color: 'var(--muted)' }}>
            Recent
          </h2>
          <div className="stack">
            {rest.map((ticket) => (
              <div className="card" key={ticket.id}>
                <div className="row">
                  <span className={`badge ${ticket.state}`}>{ticket.state}</span>
                  <span className="meta" style={{ textAlign: 'right' }}>
                    {new Date(ticket.created * 1000).toLocaleTimeString()}
                  </span>
                </div>
                <p style={{ marginTop: 8 }}>{title(ticket.tool)}</p>
              </div>
            ))}
          </div>
        </>
      ) : null}
    </div>
  )
}
