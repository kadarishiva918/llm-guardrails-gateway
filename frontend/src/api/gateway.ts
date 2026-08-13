import client from './client'

export interface Violation {
  rule: string
  detail: string
  severity: string
}

export interface ChatRequest {
  prompt: string
  user_id?: string
  response_schema?: Record<string, unknown> | null
}

export interface ChatResponse {
  status: 'allowed' | 'blocked' | 'fallback'
  output: unknown
  violations: Violation[]
  retry_count: number
}

export interface ViolationRecord {
  timestamp: string
  user_id: string | null
  prompt_snippet: string
  violations: Violation[]
  stage: 'input' | 'output'
}

export interface RecentViolationsResponse {
  total: number
  records: ViolationRecord[]
}

export const postChat = (body: ChatRequest) =>
  client.post<ChatResponse>('/v1/chat', body).then(r => r.data)

export const getViolations = (n = 50) =>
  client.get<RecentViolationsResponse>(`/v1/violations/recent?n=${n}`).then(r => r.data)
