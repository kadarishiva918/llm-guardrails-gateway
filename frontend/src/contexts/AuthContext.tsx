/**
 * Auth Context — JWT token management and current user state.
 */
import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  type ReactNode,
} from 'react'
import client from '@/api/client'
import { useDemo } from '@/contexts/DemoContext'

interface User {
  id: string
  username: string
  email: string
  role: 'admin' | 'policy_editor' | 'viewer'
  is_active: boolean
}

interface AuthContextValue {
  user: User | null
  token: string | null
  isLoading: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  isAdmin: boolean
  isPolicyEditor: boolean
}

const DEMO_USER: User = {
  id: 'demo-user',
  username: 'demo',
  email: 'demo@guardrails.local',
  role: 'admin',
  is_active: true,
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  token: null,
  isLoading: true,
  login: async () => {},
  logout: () => {},
  isAdmin: false,
  isPolicyEditor: false,
})

const TOKEN_KEY = 'gw_access_token'
const REFRESH_KEY = 'gw_refresh_token'

export function AuthProvider({ children }: { children: ReactNode }) {
  const { isDemoMode, isChecking: demoChecking } = useDemo()
  const [user, setUser] = useState<User | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    if (demoChecking) return

    if (isDemoMode) {
      setUser(DEMO_USER)
      setToken(null)
      setIsLoading(false)
      return
    }

    const saved = localStorage.getItem(TOKEN_KEY)
    if (saved) {
      setToken(saved)
      client.defaults.headers.common['Authorization'] = `Bearer ${saved}`
      client
        .get('/auth/me')
        .then(r => setUser(r.data))
        .catch(() => {
          localStorage.removeItem(TOKEN_KEY)
          localStorage.removeItem(REFRESH_KEY)
          setToken(null)
        })
        .finally(() => setIsLoading(false))
    } else {
      setIsLoading(false)
    }
  }, [isDemoMode, demoChecking])

  const login = useCallback(
    async (username: string, password: string) => {
      if (isDemoMode) {
        setUser({ ...DEMO_USER, username: username || 'demo' })
        return
      }
      const resp = await client.post('/auth/login', { username, password })
      const { access_token, refresh_token } = resp.data
      localStorage.setItem(TOKEN_KEY, access_token)
      localStorage.setItem(REFRESH_KEY, refresh_token)
      client.defaults.headers.common['Authorization'] = `Bearer ${access_token}`
      setToken(access_token)
      const me = await client.get('/auth/me')
      setUser(me.data)
    },
    [isDemoMode],
  )

  const logout = useCallback(() => {
    if (isDemoMode) {
      setUser(DEMO_USER)
      return
    }
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
    delete client.defaults.headers.common['Authorization']
    setToken(null)
    setUser(null)
  }, [isDemoMode])

  const isAdmin = user?.role === 'admin'
  const isPolicyEditor = user?.role === 'admin' || user?.role === 'policy_editor'

  return (
    <AuthContext.Provider
      value={{ user, token, isLoading, login, logout, isAdmin, isPolicyEditor }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
