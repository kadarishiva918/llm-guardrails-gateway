import client from './client'
import { getDemoMode } from '@/demo/state'
import { demoChat, DEMO_VIOLATIONS } from '@/demo/mocks'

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

export const postChat = async (body: ChatRequest) => {
  if (getDemoMode()) {
    await new Promise(r => setTimeout(r, 900))
    return demoChat(body)
  }
  return client.post<ChatResponse>('/v1/chat', body).then(r => r.data)
}

export const getViolations = async (n = 50) => {
  if (getDemoMode()) {
    await new Promise(r => setTimeout(r, 300))
    return { ...DEMO_VIOLATIONS, records: DEMO_VIOLATIONS.records.slice(0, n) }
  }
  return client.get<RecentViolationsResponse>(`/v1/violations/recent?n=${n}`).then(r => r.data)
}
