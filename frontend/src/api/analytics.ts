/**
 * Analytics API — typed wrappers for /v1/analytics/* endpoints.
 */
import client from './client'
import { getDemoMode } from '@/demo/state'
import {
  demoCostData,
  demoOverview,
  demoProviderBreakdown,
  demoViolationsTimeseries,
} from '@/demo/mocks'

export interface OverviewData {
  requests_today: number
  requests_yesterday: number
  request_delta: number
  blocked_today: number
  block_rate_pct: number
  cost_today_usd: number
  cost_delta_usd: number
  tokens_today: number
  active_policies: number
  as_of: string
}

export interface ViolationTimeseries {
  period_days: number
  group_by: string
  data: Array<{
    bucket: string
    status: string
    stage: string
    count: number
  }>
}

export interface CostData {
  period_days: number
  total_requests: number
  total_tokens: number
  total_cost_usd: number
  per_provider: Record<string, {
    requests: number
    total_tokens: number
    cost_usd: number
    models: Record<string, number>
  }>
  daily_timeseries: Array<{
    date: string
    requests: number
    cost_usd: number
    total_tokens: number
  }>
}

export interface ProviderBreakdown {
  period_days: number
  data: Array<{
    provider: string
    model: string
    requests: number
    total_tokens: number
    total_cost_usd: number
    avg_latency_ms: number
    allowed: number
    blocked: number
  }>
}

export const analyticsApi = {
  getOverview: async () => {
    if (getDemoMode()) return demoOverview()
    return client.get<OverviewData>('/v1/analytics/overview').then(r => r.data)
  },

  getViolationsTimeseries: async (days = 7, groupBy: 'hour' | 'day' = 'day') => {
    if (getDemoMode()) return demoViolationsTimeseries(days)
    return client.get<ViolationTimeseries>('/v1/analytics/violations', {
      params: { days, group_by: groupBy },
    }).then(r => r.data)
  },

  getCostTimeseries: async (days = 7) => {
    if (getDemoMode()) return demoCostData(days)
    return client.get<CostData>('/v1/analytics/cost', { params: { days } }).then(r => r.data)
  },

  getProviderBreakdown: async (days = 7) => {
    if (getDemoMode()) return demoProviderBreakdown(days)
    return client.get<ProviderBreakdown>('/v1/analytics/providers', { params: { days } }).then(r => r.data)
  },

  getRateLimitStats: async () => {
    if (getDemoMode()) {
      return { users_near_limit: 2, total_tracked: 48 }
    }
    return client.get('/v1/analytics/rate-limits').then(r => r.data)
  },
}
