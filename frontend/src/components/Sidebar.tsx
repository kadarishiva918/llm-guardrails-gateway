import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  ShieldCheck,
  ShieldAlert,
  ScrollText,
  FileCode2,
  HeartPulse,
  BookOpen,
  Shield,
  Zap,
  BarChart3,
  Settings,
  LogOut,
  User,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuth } from '@/contexts/AuthContext'

const NAV_SECTIONS = [
  {
    label: 'Core',
    items: [
      { to: '/',           icon: LayoutDashboard, label: 'Overview',        minRole: null },
      { to: '/gateway',    icon: Zap,             label: 'Gateway Tester',  minRole: null },
      { to: '/violations', icon: ScrollText,      label: 'Audit Logs',      minRole: null },
      { to: '/analytics',  icon: BarChart3,       label: 'Analytics',       minRole: null },
    ],
  },
  {
    label: 'Configuration',
    items: [
      { to: '/policy',     icon: FileCode2,       label: 'Policy Engine',   minRole: null },
      { to: '/health',     icon: HeartPulse,      label: 'System Health',   minRole: null },
      { to: '/api-docs',   icon: BookOpen,        label: 'API Docs',        minRole: null },
    ],
  },
  {
    label: 'Administration',
    items: [
      { to: '/admin',      icon: Settings,        label: 'Admin Panel',     minRole: 'admin' as const },
    ],
  },
]

const ROLE_COLORS: Record<string, string> = {
  admin: '#ef4444',
  policy_editor: '#f59e0b',
  viewer: '#6366f1',
}

export default function Sidebar() {
  const { user, logout, isAdmin } = useAuth()

  return (
    <aside
      className="fixed inset-y-0 left-0 z-30 w-64 flex flex-col"
      style={{
        background: 'linear-gradient(180deg, #0d1526 0%, #080e1b 100%)',
        borderRight: '1px solid rgba(255,255,255,0.06)',
      }}
    >
      {/* ── Logo / Brand ── */}
      <div
        className="flex items-center gap-3 px-5 h-16 flex-shrink-0"
        style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}
      >
        <div
          className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
          style={{
            background: 'linear-gradient(135deg, #4f46e5 0%, #06b6d4 100%)',
            boxShadow: '0 0 16px rgba(99,102,241,0.4), 0 4px 12px rgba(0,0,0,0.3)',
          }}
        >
          <Shield className="text-white" size={18} />
        </div>

        <div className="flex flex-col leading-tight">
          <span
            className="font-bold text-sm tracking-tight"
            style={{
              background: 'linear-gradient(135deg, #818cf8, #22d3ee)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
          >
            LLM Guardrails
          </span>
          <span
            className="text-[9px] font-bold tracking-[0.18em] uppercase"
            style={{ color: '#334155' }}
          >
            Enterprise · v3.0
          </span>
        </div>
      </div>

      {/* ── Nav sections ── */}
      <nav className="flex-1 px-3 py-5 space-y-6 overflow-y-auto">
        {NAV_SECTIONS.map(({ label, items }) => {
          // Filter admin-only items
          const visibleItems = items.filter(
            item => !item.minRole || (item.minRole === 'admin' && isAdmin)
          )
          if (visibleItems.length === 0) return null
          return (
            <div key={label}>
              <p className="section-title px-3 mb-2">{label}</p>
              <div className="space-y-0.5">
                {visibleItems.map(({ to, icon: Icon, label: itemLabel }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === '/'}
                    className={({ isActive }) =>
                      cn(isActive ? 'nav-item-active' : 'nav-item', 'w-full')
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <Icon
                          size={15}
                          className={isActive ? 'text-indigo-400' : 'text-slate-600'}
                        />
                        <span className="truncate">{itemLabel}</span>
                      </>
                    )}
                  </NavLink>
                ))}
              </div>
            </div>
          )
        })}
      </nav>

      {/* ── Guardrails status + user ── */}
      <div
        className="px-4 py-4 space-y-3"
        style={{ borderTop: '1px solid rgba(255,255,255,0.06)' }}
      >
        {/* Active monitoring */}
        <div className="flex items-center gap-2">
          <span className="live-dot" />
          <span className="text-xs font-semibold" style={{ color: '#34d399' }}>
            Active · Monitoring
          </span>
        </div>

        {/* Guardrail pills */}
        <div className="flex flex-wrap gap-1.5">
          <span className="badge-cyan text-[10px] px-2 py-0.5 rounded-full font-semibold">
            <ShieldCheck size={9} className="inline mr-0.5" />
            Input
          </span>
          <span className="badge-blue text-[10px] px-2 py-0.5 rounded-full font-semibold">
            <ShieldAlert size={9} className="inline mr-0.5" />
            Output
          </span>
        </div>

        {/* Current user */}
        {user && (
          <div
            className="flex items-center gap-2 p-2 rounded-xl"
            style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.06)' }}
          >
            <div
              className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0"
              style={{ background: `${ROLE_COLORS[user.role]}30`, color: ROLE_COLORS[user.role] }}
            >
              {user.username.slice(0, 2).toUpperCase()}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-medium text-slate-300 truncate">{user.username}</p>
              <p
                className="text-[10px] font-semibold capitalize"
                style={{ color: ROLE_COLORS[user.role] }}
              >
                {user.role.replace('_', ' ')}
              </p>
            </div>
            <button
              onClick={logout}
              className="p-1 text-slate-600 hover:text-slate-300 transition"
              title="Sign out"
            >
              <LogOut size={13} />
            </button>
          </div>
        )}
      </div>
    </aside>
  )
}
