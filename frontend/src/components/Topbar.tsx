import { useLocation } from 'react-router-dom'
import { Menu, Moon, Shield, Sun } from 'lucide-react'
import DemoBadge from '@/components/DemoBadge'
import { useDemo } from '@/contexts/DemoContext'
import { useTheme } from '@/contexts/ThemeContext'
import { useLayout } from '@/contexts/LayoutContext'
import { cn } from '@/lib/utils'

const PAGE_TITLES: Record<string, { title: string; subtitle: string }> = {
  '/': { title: 'Overview', subtitle: 'Gateway health & activity at a glance' },
  '/playground': { title: 'Playground', subtitle: 'Test prompts through the guardrails pipeline' },
  '/violations': { title: 'Violations', subtitle: 'Searchable audit log with severity filters' },
  '/policies': { title: 'Policies', subtitle: 'YAML rules and friendly policy editor' },
  '/analytics': { title: 'Analytics', subtitle: 'Cost, latency, and violation trends' },
  '/settings': { title: 'Settings', subtitle: 'Theme, API connection, and tools' },
  '/health': { title: 'System Health', subtitle: 'Component status checks' },
  '/api-docs': { title: 'API Documentation', subtitle: 'OpenAPI reference' },
  '/admin': { title: 'Administration', subtitle: 'Users and platform controls' },
}

export default function Topbar() {
  const { pathname } = useLocation()
  const info = PAGE_TITLES[pathname] ?? {
    title: 'LLM Guardrails Gateway',
    subtitle: 'Enterprise LLM safety middleware',
  }
  const { isDemoMode } = useDemo()
  const { theme, toggleTheme } = useTheme()
  const { sidebarCollapsed, setMobileOpen } = useLayout()

  const left = sidebarCollapsed ? 'md:left-[4.5rem]' : 'md:left-64'

  return (
    <header
      className={cn(
        'fixed top-0 left-0 right-0 z-20 h-16 flex items-center px-4 sm:px-6 gap-4 topbar-shell transition-[left] duration-300',
        left,
      )}
    >
      <button
        type="button"
        className="md:hidden p-2 rounded-lg text-theme-muted hover:bg-theme-hover"
        aria-label="Open navigation"
        onClick={() => setMobileOpen(true)}
      >
        <Menu size={20} />
      </button>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2.5 flex-wrap">
          <Shield size={15} className="text-brand-400 flex-shrink-0" />
          <h1 className="text-sm font-bold text-theme-primary leading-tight truncate">{info.title}</h1>
          <span className="hidden lg:inline text-[11px] px-2 py-0.5 rounded font-medium text-theme-muted bg-theme-hover">
            {info.subtitle}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3 flex-shrink-0">
        <DemoBadge />
        <div
          className={cn(
            'hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold',
            isDemoMode
              ? 'text-amber-400 border border-amber-500/30 bg-amber-500/10'
              : 'text-emerald-400 border border-emerald-500/30 bg-emerald-500/10',
          )}
        >
          <span className="live-dot w-1.5 h-1.5" />
          {isDemoMode ? 'Demo dataset' : 'Live API'}
        </div>
        <button
          type="button"
          onClick={toggleTheme}
          className="p-2 rounded-lg text-theme-muted hover:text-theme-secondary hover:bg-theme-hover transition"
          aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
        >
          {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
        </button>
        <div className="hidden xs:flex items-center text-xs font-mono px-3 py-1.5 rounded-full text-theme-muted bg-theme-hover border border-theme">
          v3.0
        </div>
      </div>
    </header>
  )
}
