/**
 * ProtectedRoute — redirects to /login if not authenticated.
 * Optionally restricts access by role.
 */
import { Navigate } from 'react-router-dom'
import { useAuth } from '@/contexts/AuthContext'
import { useDemo } from '@/contexts/DemoContext'
import { Loader2 } from 'lucide-react'
import type { ReactNode } from 'react'

interface Props {
  children: ReactNode
  /** If provided, user must have this role (or admin) */
  minRole?: 'viewer' | 'policy_editor' | 'admin'
}

const ROLE_RANK = { viewer: 0, policy_editor: 1, admin: 2 }

export default function ProtectedRoute({ children, minRole }: Props) {
  const { user, isLoading } = useAuth()
  const { isChecking: demoChecking } = useDemo()

  if (isLoading || demoChecking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#0a0f1e]">
        <Loader2 size={32} className="animate-spin text-indigo-400" />
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  if (minRole && ROLE_RANK[user.role] < ROLE_RANK[minRole]) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-4">
        <p className="text-2xl font-bold text-red-400">Access Denied</p>
        <p className="text-slate-400">
          This page requires the <span className="text-indigo-400 font-semibold">{minRole}</span> role.
        </p>
      </div>
    )
  }

  return <>{children}</>
}
