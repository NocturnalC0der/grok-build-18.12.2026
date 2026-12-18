import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../api'
import type { VaultItem } from '../types'

export function Vault() {
  const [items, setItems] = useState<VaultItem[]>([])
  const [error, setError] = useState('')
  const [kind, setKind] = useState('addr')
  const [label, setLabel] = useState('')
  const [value, setValue] = useState('')
  const [host, setHost] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    try {
      setItems(await api.vault())
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load vault')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  async function onAdd(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.addVault({
        kind,
        label,
        value,
        host: host || undefined,
      })
      setLabel('')
      setValue('')
      setHost('')
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <h1>Vault</h1>
      <p className="lede">Agents get a name like card:visa and a mask like Visa •••• 4242. The real value never leaves the toolbox.</p>
      {error ? <div className="flash" style={{ marginBottom: 12 }}>{error}</div> : null}
      <div className="stack">
        {items.length === 0 ? <div className="empty card">Nothing saved yet. Add an address or a test card below.</div> : null}
        {items.map((item) => (
          <div className="card" key={item.handle}>
            <h2>{item.mask}</h2>
            <p>{item.kind === 'card' ? 'Payment' : item.kind === 'login' ? 'Login' : 'Profile'}</p>
            <span className="handle">{item.handle}</span>
          </div>
        ))}
      </div>

      <form className="card stack" style={{ marginTop: 16 }} onSubmit={onAdd}>
        <h2>Add entry</h2>
        <p>Use test values only, for example the card number 4242 4242 4242 4242.</p>
        <label className="field">
          Kind
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="addr">Address</option>
            <option value="card">Card (test)</option>
            <option value="login">Login / session</option>
          </select>
        </label>
        <label className="field">
          Label
          <input
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder={kind === 'card' ? 'Visa' : kind === 'login' ? 'ÖBB' : 'Home'}
            required
          />
        </label>
        <label className="field">
          Value
          <textarea
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder={
              kind === 'card'
                ? '4242424242424242'
                : kind === 'login'
                  ? 'session or refresh token'
                  : 'Street, city'
            }
            required
          />
        </label>
        {kind === 'login' ? (
          <label className="field">
            Allowed host (optional)
            <input
              value={host}
              onChange={(e) => setHost(e.target.value)}
              placeholder="tickets.oebb.at"
            />
          </label>
        ) : null}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? 'Saving…' : 'Save to vault'}
        </button>
      </form>
    </div>
  )
}
