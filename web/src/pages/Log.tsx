import { useEffect, useState } from 'react'
import { api } from '../api'
import type { LogEntry } from '../types'

function pretty(value: unknown) {
  if (!value || typeof value !== 'object') return String(value ?? '')
  return Object.entries(value as Record<string, unknown>)
    .map(([k, v]) => `${k}: ${typeof v === 'string' ? v : JSON.stringify(v)}`)
    .join('\n')
}

export function Log() {
  const [entries, setEntries] = useState<LogEntry[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    async function load() {
      try {
        const rows = await api.log()
        if (alive) {
          setEntries(rows)
          setError('')
        }
      } catch (err) {
        if (alive) setError(err instanceof Error ? err.message : 'Failed to load log')
      }
    }
    void load()
    const id = window.setInterval(() => void load(), 3000)
    return () => {
      alive = false
      window.clearInterval(id)
    }
  }, [])

  return (
    <div className="page">
      <h1>Log</h1>
      <p className="lede">
        Every call your agents made. Left is what the agent sent, right is what the site received from your vault (shown masked).
      </p>
      {error ? <div className="flash" style={{ marginBottom: 12 }}>{error}</div> : null}
      <div className="stack">
        {entries.length === 0 ? <div className="empty card">No calls yet.</div> : null}
        {entries.map((entry, i) => (
          <div className="card" key={`${entry.time}-${entry.tool}-${i}`}>
            <div className="row">
              <span className={`badge ${entry.status === 'waiting' ? 'waiting' : 'done'}`}>
                {entry.status}
              </span>
              <span className="meta" style={{ textAlign: 'right' }}>
                {new Date(entry.time * 1000).toLocaleString()}
              </span>
            </div>
            <h2 style={{ marginTop: 10 }}>{entry.tool.replace(/_/g, ' ')}</h2>
            <p>{entry.summary.split(' · ').slice(0, 3).join(', ')}</p>
            <div className="compare">
              <div>
                <h3>Agent saw</h3>
                <pre>{pretty(entry.agent_saw ?? entry.args_redacted)}</pre>
              </div>
              <div>
                <h3>Site got</h3>
                <pre>{pretty(entry.site_got ?? entry.args_redacted)}</pre>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
