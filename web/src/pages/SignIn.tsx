import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../auth'

export function SignIn() {
  const { login, signup } = useAuth()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [canSignup, setCanSignup] = useState(false)

  useEffect(() => {
    fetch('/api/auth/options')
      .then((r) => (r.ok ? r.json() : { signup: false }))
      .then((o: { signup?: boolean }) => setCanSignup(Boolean(o.signup)))
      .catch(() => setCanSignup(false))
  }, [])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (mode === 'login') await login(email, password)
      else await signup(email, password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-screen">
      <img className="mark" src="/icon.svg" alt="" />
      <h1>Toolbox</h1>
      <p className="lede">
        Your agents use your saved address and card without ever seeing them. Anything that spends money waits for your OK here.
      </p>
      <form className="stack" onSubmit={onSubmit}>
        <label className="field">
          Email
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        <label className="field">
          Password
          <input
            type="password"
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error ? <div className="flash">{error}</div> : null}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? 'Working…' : mode === 'login' ? 'Sign in' : 'Create test account'}
        </button>
        {canSignup ? (
          <button
            className="ghost"
            type="button"
            onClick={() => setMode(mode === 'login' ? 'signup' : 'login')}
          >
            {mode === 'login' ? 'Need an account? Sign up' : 'Have an account? Sign in'}
          </button>
        ) : null}
      </form>
    </div>
  )
}
