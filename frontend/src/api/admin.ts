import client from './client'

export interface PolicyReloadResponse {
  success: boolean
  message: string
}

export interface HealthResponse {
  status: string
  version: string
}

export const reloadPolicy = () =>
  client.post<PolicyReloadResponse>('/admin/reload-policy').then(r => r.data)

export const getPolicy = () =>
  client.get<Record<string, unknown>>('/admin/policy').then(r => r.data)

export const getHealth = () =>
  client.get<HealthResponse>('/admin/health').then(r => r.data)
