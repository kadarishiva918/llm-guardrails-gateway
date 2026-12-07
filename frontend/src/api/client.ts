/**
 * Centralized API client with Authorization header injection.
 * Token is managed by AuthContext and stored in localStorage.
 */
import axios from 'axios'
import { getApiBaseUrl, getBasename } from '@/config/env'

const client = axios.create({
  baseURL: getApiBaseUrl(),
  timeout: 60_000,
  headers: { 'Content-Type': 'application/json' },
})

client.interceptors.response.use(
  r => r,
  err => {
    if (err?.response?.status === 401) {
      localStorage.removeItem('gw_access_token')
      localStorage.removeItem('gw_refresh_token')
      delete client.defaults.headers.common['Authorization']
      const loginPath = `${getBasename()}/login`.replace(/\/+/g, '/')
      if (!window.location.pathname.includes('/login')) {
        window.location.href = loginPath
      }
    }
    return Promise.reject(err)
  }
)

export default client
