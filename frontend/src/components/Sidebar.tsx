import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  ShieldCheck,
  ShieldAlert,
  ScrollText,
  FileCode2,
  Shield,
  Zap,
  BarChart3,
  Settings,
  LogOut,
  PanelLeftClose,
  PanelLeft,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuth } from '@/contexts/AuthContext'
import { useLayout } from '@/contexts/LayoutContext'

const NAV_ITEMS = [
  { to: '/', icon: LayoutDashboard, label: 'Overview' },
  { to: '/playground', icon: Zap, label: 'Playground' },
  { to: '/violations', icon: ScrollText, label: 'Violations' },
  { to: '/policies', icon: FileCode2, label: 'Policies' },
  { to: '/analytics', icon: BarChart3, label: 'Analytics' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

const ROLE_COLORS: Record<string, string> = {
  admin: '#ef4444',
  policy_editor: '#f59e0b',
  viewer: '#6366f1',
}

export default function Sidebar() {
  const { user, logout } = useAuth()
  const { sidebarCollapsed, toggleSidebar, mobileOpen, setMobileOpen } = useLayout()

  const width = sidebarCollapsed ? 'w-[4.5rem]' : 'w-64'

  return (
    <aside
      className={cn(
        'fixed inset-y-0 left-0 z-30 flex flex-col sidebar-shell transition-all duration-300',
        width,
        mobileOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0',
      )}
    >
      <div className="flex items-center gap-3 px-4 h-16 flex-shrink-0 border-b border-theme">
        <div
          className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 shadow-glow"
          style={{ background: 'linear-gradient(135deg, #4f46e5 0%, #06b6d4 100%)' }}
        >
          <Shield className="text-white" size={18} />
        </div>
        {!sidebarCollapsed && (
          <div className="flex flex-col leading-tight min-w-0">
            <span className="font-bold text-sm tracking-tight text-gradient-brand truncate">
              LLM Guardrails
            </span>
            <span className="text-[9px] font-bold tracking-[0.18em] uppercase text-theme-muted">
              Gateway
            </span>
          </div>
        )}
        <button
          type="button"
          onClick={toggleSidebar}
          className="ml-auto hidden md:flex p-1.5 rounded-lg text-theme-muted hover:text-theme-secondary hover:bg-theme-hover transition"
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {sidebarCollapsed ? <PanelLeft size={16} /> : <PanelLeftClose size={16} />}
        </button>
      </div>

      <nav className="flex-1 px-2 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            onClick={() => setMobileOpen(false)}
            title={sidebarCollapsed ? label : undefined}
            className={({ isActive }) =>
              cn(isActive ? 'nav-item-active' : 'nav-item', 'w-full', sidebarCollapsed && 'justify-center px-2')
            }
          >
            {({ isActive }) => (
              <>
                <Icon size={18} className={isActive ? 'text-brand-400' : 'text-theme-muted'} />
                {!sidebarCollapsed && <span className="truncate">{label}</span>}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="px-3 py-4 space-y-3 border-t border-theme">
        {!sidebarCollapsed && (
          <>
            <div className="flex items-center gap-2">
              <span className="live-dot" />
              <span className="text-xs font-semibold text-emerald-400">Monitoring</span>
            </div>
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
          </>
        )}

        {user && (
          <div
            className={cn(
              'flex items-center gap-2 p-2 rounded-xl bg-theme-hover border border-theme',
              sidebarCollapsed && 'justify-center',
            )}
          >
            <div
              className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0"
              style={{ background: `${ROLE_COLORS[user.role]}30`, color: ROLE_COLORS[user.role] }}
            >
              {user.username.slice(0, 2).toUpperCase()}
            </div>
            {!sidebarCollapsed && (
              <>
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-theme-secondary truncate">{user.username}</p>
                  <p className="text-[10px] font-semibold capitalize" style={{ color: ROLE_COLORS[user.role] }}>
                    {user.role.replace('_', ' ')}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={logout}
                  className="p-1 text-theme-muted hover:text-theme-secondary transition"
                  title="Sign out"
                >
                  <LogOut size={13} />
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
