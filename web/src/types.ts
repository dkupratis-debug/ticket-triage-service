export type Role = 'agent' | 'admin'

export type TicketStatus = 'open' | 'in_progress' | 'resolved' | 'closed'

export type Priority = 'low' | 'normal' | 'high' | 'urgent'

export type Category = 'billing' | 'bug' | 'account' | 'how-to' | 'other'

export type User = {
  id: number
  email: string
  role: Role
  is_active: boolean
}

export type Ticket = {
  id: number
  title: string
  description: string
  customer_email: string
  status: TicketStatus
  priority: Priority | null
  stated_priority: Priority | null
  category: Category | null
  triage_reason: string | null
  triage_overridden: boolean
  created_at: string
  updated_at: string
}

export const STATUSES: TicketStatus[] = ['open', 'in_progress', 'resolved', 'closed']
export const PRIORITIES: Priority[] = ['low', 'normal', 'high', 'urgent']
export const CATEGORIES: Category[] = ['billing', 'bug', 'account', 'how-to', 'other']

export const STATUS_LABELS: Record<TicketStatus, string> = {
  open: 'Open',
  in_progress: 'In progress',
  resolved: 'Resolved',
  closed: 'Closed',
}
