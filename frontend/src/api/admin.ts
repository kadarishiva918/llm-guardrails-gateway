import client from './client'
import { getDemoMode } from '@/demo/state'
import { DEMO_POLICY_JSON } from '@/demo/mocks'

export interface PolicyReloadResponse {
  success: boolean
  message: string
}

export interface HealthResponse {
  status: string
  version: string
}

export const reloadPolicy = async () => {
  if (getDemoMode()) {
    await new Promise(r => setTimeout(r, 400))
    return { success: true, message: 'Demo: policy reload simulated.' }
  }
  return client.post<PolicyReloadResponse>('/admin/reload-policy').then(r => r.data)
}

export const getPolicy = async () => {
  if (getDemoMode()) {
    await new Promise(r => setTimeout(r, 200))
    return { ...DEMO_POLICY_JSON }
  }
  return client.get<Record<string, unknown>>('/admin/policy').then(r => r.data)
}

export const getHealth = async () => {
  if (getDemoMode()) {
    return { status: 'ok', version: 'demo' }
  }
  return client.get<HealthResponse>('/admin/health').then(r => r.data)
}
