import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import axios from 'axios'
import { getApiBaseUrl, isDemoModeForced } from '@/config/env'
import { setDemoMode } from '@/demo/state'

interface DemoContextValue {
  isDemoMode: boolean
  isChecking: boolean
}

const DemoContext = createContext<DemoContextValue>({
  isDemoMode: false,
  isChecking: true,
})

export function DemoProvider({ children }: { children: ReactNode }) {
  const [isDemoMode, setIsDemoMode] = useState(isDemoModeForced())
  const [isChecking, setIsChecking] = useState(!isDemoModeForced())

  useEffect(() => {
    if (isDemoModeForced()) {
      setDemoMode(true)
      setIsChecking(false)
      return
    }

    let cancelled = false
    const base = getApiBaseUrl()
    const healthUrl = base ? `${base}/health` : '/health'

    axios
      .get(healthUrl, { timeout: 4000 })
      .then(() => {
        if (!cancelled) {
          setDemoMode(false)
          setIsDemoMode(false)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setDemoMode(true)
          setIsDemoMode(true)
        }
      })
      .finally(() => {
        if (!cancelled) setIsChecking(false)
      })

    return () => {
      cancelled = true
    }
  }, [])

  return (
    <DemoContext.Provider value={{ isDemoMode, isChecking }}>
      {children}
    </DemoContext.Provider>
  )
}

export const useDemo = () => useContext(DemoContext)
