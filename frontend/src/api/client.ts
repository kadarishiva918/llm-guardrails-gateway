/**
 * Centralized API client with Authorization header injection.
 * Token is managed by AuthContext and stored in localStorage.
 */
import axios from 'axios'

const client = axios.create({
  baseURL: '',          // Vite proxy handles /v1, /auth, /admin → port 8000
  timeout: 60_000,
  headers: { 'Content-Type': 'application/json' },
})

// Response interceptor — convert 401 to redirect
client.interceptors.response.use(
  r => r,
  err => {
    if (err?.response?.status === 401) {
      localStorage.removeItem('gw_access_token')
      localStorage.removeItem('gw_refresh_token')
      delete client.defaults.headers.common['Authorization']
      if (!window.location.pathname.includes('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(err)
  }
)

export default client
