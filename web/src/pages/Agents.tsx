import { useEffect, useState } from 'react'
import { api } from '../api'
import type { AgentToken } from '../types'

export function Agents() {
  const [tokens, setTokens] = useState<AgentToken[]>([])
  const [fresh, setFresh] = useState<{ token: string; mcp_url: string } | null>(null)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    try {
      setTokens(await api.agents())
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load agents')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  async function issue() {
    setBusy(true)
    setError('')
    try {
      const res = await api.issueToken()
      setFresh({ token: res.token, mcp_url: res.mcp_url })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create token')
    } finally {
      setBusy(false)
    }
  }

  async function revoke(id: string) {
    if (!window.confirm('Revoke this token? The agent using it stops working right away.')) return
    setBusy(true)
    try {
      await api.revokeToken(id)
      if (fresh) setFresh(null)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Revoke failed')
    } finally {
      setBusy(false)
    }
  }

  async function copy(text: string, key: string) {
    await navigator.clipboard.writeText(text)
    setCopied(key)
    window.setTimeout(() => setCopied(''), 1600)
  }

  return (
    <div className="page">
      <h1>Agents</h1>
      <p className="lede">
        Create one token per agent. Mazed, Grok or any MCP client works, and you can revoke each token on its own.
      </p>
      {error ? <div className="flash" style={{ marginBottom: 12 }}>{error}</div> : null}

      {fresh ? (
        <div className="card stack" style={{ marginBottom: 12 }}>
          <div className="okflash">Token shown once. Copy it now.</div>
          <label className="field">
            MCP URL
            <input readOnly value={fresh.mcp_url} />
          </label>
          <div className="actions">
            <button className="ghost" type="button" onClick={() => void copy(fresh.mcp_url, 'url')}>
              {copied === 'url' ? 'Copied' : 'Copy URL'}
            </button>
          </div>
          <label className="field">
            Bearer token
            <textarea readOnly value={fresh.token} className="mono" />
          </label>
          <div className="actions">
            <button className="ghost" type="button" onClick={() => void copy(fresh.token, 'tok')}>
              {copied === 'tok' ? 'Copied' : 'Copy token'}
            </button>
          </div>
        </div>
      ) : null}

      <button className="primary" type="button" onClick={() => void issue()} disabled={busy}>
        {busy ? 'Working…' : 'Create agent token'}
      </button>

      <div className="stack" style={{ marginTop: 16 }}>
        {tokens.length === 0 ? (
          <div className="empty card">No agent tokens yet. Create one to connect an agent.</div>
        ) : (
          tokens.map((t) => (
            <div className="card" key={t.id}>
              <h2>Token {t.id}</h2>
              <p>Created {new Date(t.created_at).toLocaleString()}</p>
              <div className="actions">
                <button className="danger" type="button" disabled={busy} onClick={() => void revoke(t.id)}>
                  Revoke
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
