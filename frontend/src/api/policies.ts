/**
 * Policies API — typed wrappers for /v1/policies/* endpoints.
 */
import client from './client'
import { getDemoMode } from '@/demo/state'
import { DEMO_POLICIES, demoPolicyDetail } from '@/demo/mocks'

export interface PolicySummary {
  id: string
  name: string
  slug: string
  version: number
  description: string | null
  department: string | null
  is_active: boolean
  is_default: boolean
  provider_override: string | null
  created_at: string
  updated_at: string
}

export interface PolicyDetail extends PolicySummary {
  yaml_content: string
}

export interface PolicyCreate {
  name: string
  slug: string
  yaml_content: string
  description?: string
  department?: string
  provider_override?: string
  is_default?: boolean
}

export interface PolicyUpdate {
  name?: string
  yaml_content?: string
  description?: string
  department?: string
  provider_override?: string
}

export interface PolicySearchResult {
  chunk_text: string
  chunk_type: string
  policy_id: string
  policy_slug: string
  policy_name: string
  similarity: number
}

export const policiesApi = {
  list: async (params?: { department?: string; is_active?: boolean }) => {
    if (getDemoMode()) {
      let list = [...DEMO_POLICIES]
      if (params?.department) list = list.filter(p => p.department === params.department)
      if (params?.is_active != null) list = list.filter(p => p.is_active === params.is_active)
      return list
    }
    return client.get<PolicySummary[]>('/v1/policies', { params }).then(r => r.data)
  },

  get: async (slug: string) => {
    if (getDemoMode()) return demoPolicyDetail(slug)
    return client.get<PolicyDetail>(`/v1/policies/${slug}`).then(r => r.data)
  },

  history: (slug: string) =>
    client.get<PolicySummary[]>(`/v1/policies/${slug}/history`).then(r => r.data),

  create: (body: PolicyCreate) =>
    client.post<PolicyDetail>('/v1/policies', body).then(r => r.data),

  update: (slug: string, body: PolicyUpdate) =>
    client.put<PolicyDetail>(`/v1/policies/${slug}`, body).then(r => r.data),

  activate: (slug: string, version: number) =>
    client.post<PolicyDetail>(`/v1/policies/${slug}/activate/${version}`).then(r => r.data),

  deactivate: (slug: string) =>
    client.delete(`/v1/policies/${slug}`),

  search: (q: string, top_k = 5, policy_slug?: string) =>
    client.get<PolicySearchResult[]>('/v1/policies/search', {
      params: { q, top_k, policy_slug },
    }).then(r => r.data),
}
