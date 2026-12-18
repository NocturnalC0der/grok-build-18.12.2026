export type VaultItem = {
  handle: string
  kind: string
  label: string
  mask: string
}

export type Ticket = {
  id: string
  user_id: string
  tool: string
  args_redacted: Record<string, unknown>
  args_hash: string
  summary_for_phone: string
  state: 'waiting' | 'approved' | 'rejected' | 'expired' | 'done' | 'failed'
  created: number
  decided_at: number | null
  result?: unknown
}

export type LogEntry = {
  time: number
  user: string
  tool: string
  class: string
  args_redacted: Record<string, unknown>
  status: string
  summary: string
  ticket_id: string | null
  agent_saw?: Record<string, unknown>
  site_got?: Record<string, unknown>
}

export type AgentToken = {
  id: string
  created_at: string
}

export type Me = {
  user_id: string
  email: string
}
