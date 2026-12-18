import type { AgentToken, LogEntry, Me, Ticket, VaultItem } from './types'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
    })
  } catch {
    throw new Error("Can't reach the toolbox. Check your connection and try again.")
  }
  if (res.status === 401 && path !== '/api/auth/login' && path !== '/api/auth/me') {
    throw new Error('You are signed out. Reload the page and sign in again.')
  }
  if (res.status === 429) throw new Error('Too many attempts. Wait 10 minutes, then try again.')
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = (await res.json()) as { detail?: string }
      if (body.detail) detail = body.detail
    } catch {
      /* ignore */
    }
    throw new Error(detail)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const api = {
  me: () => request<Me>('/api/auth/me'),
  signup: (email: string, password: string) =>
    request<Me>('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  login: (email: string, password: string) =>
    request<Me>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),
  vault: () => request<VaultItem[]>('/api/vault'),
  addVault: (body: { kind: string; label: string; value: string; host?: string }) =>
    request<VaultItem>('/api/vault', { method: 'POST', body: JSON.stringify(body) }),
  tickets: (state?: string) =>
    request<Ticket[]>(state ? `/api/tickets?state=${encodeURIComponent(state)}` : '/api/tickets'),
  decide: (id: string, approve: boolean, args_hash: string) =>
    request<Ticket>(`/api/tickets/${id}/decide`, {
      method: 'POST',
      body: JSON.stringify({ approve, args_hash }),
    }),
  log: () => request<LogEntry[]>('/api/log'),
  agents: () => request<AgentToken[]>('/api/agents'),
  issueToken: () =>
    request<{ token: string; mcp_url: string; id: string }>('/api/agents/token', {
      method: 'POST',
    }),
  revokeToken: (id: string) =>
    request<{ ok: boolean }>(`/api/agents/${id}`, { method: 'DELETE' }),
}
