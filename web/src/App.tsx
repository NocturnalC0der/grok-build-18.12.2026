import type { ReactNode } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import { SignIn } from './pages/SignIn'
import { Vault } from './pages/Vault'
import { Agents } from './pages/Agents'
import { Tickets } from './pages/Tickets'
import { Log } from './pages/Log'

function Shell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <strong>Toolbox</strong>
          <span>{user?.email}</span>
        </div>
        <button className="linkish" type="button" onClick={() => void logout()}>
          Sign out
        </button>
      </header>
      {children}
      <nav className="nav">
        <NavLink to="/vault" className={({ isActive }) => (isActive ? 'active' : undefined)}>
          Vault
        </NavLink>
        <NavLink to="/agents" className={({ isActive }) => (isActive ? 'active' : undefined)}>
          Agents
        </NavLink>
        <NavLink to="/tickets" className={({ isActive }) => (isActive ? 'active' : undefined)}>
          Tickets
        </NavLink>
        <NavLink to="/log" className={({ isActive }) => (isActive ? 'active' : undefined)}>
          Log
        </NavLink>
      </nav>
    </div>
  )
}

export default function App() {
  const { user, loading } = useAuth()

  if (loading) {
    return (
      <div className="auth-screen">
        <p className="lede">Loading…</p>
      </div>
    )
  }

  if (!user) return <SignIn />

  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Navigate to="/tickets" replace />} />
        <Route path="/vault" element={<Vault />} />
        <Route path="/agents" element={<Agents />} />
        <Route path="/tickets" element={<Tickets />} />
        <Route path="/log" element={<Log />} />
        <Route path="*" element={<Navigate to="/tickets" replace />} />
      </Routes>
    </Shell>
  )
}
