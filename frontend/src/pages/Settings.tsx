import { Link } from 'react-router-dom'
import { BookOpen, HeartPulse, Settings2, Sun, Moon } from 'lucide-react'
import { getApiBaseUrl } from '@/config/env'
import { useDemo } from '@/contexts/DemoContext'
import { useTheme } from '@/contexts/ThemeContext'
import DemoBadge from '@/components/DemoBadge'

export default function Settings() {
  const { isDemoMode } = useDemo()
  const { theme, toggleTheme } = useTheme()
  const apiUrl = getApiBaseUrl() || '(same origin / dev proxy)'

  return (
    <div className="space-y-8 animate-fade-in max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-theme-primary tracking-tight">Settings</h1>
        <p className="text-sm text-theme-muted mt-1">
          Environment, appearance, and links to operational tools.
        </p>
      </div>

      <section className="card-solid rounded-xl p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Settings2 size={16} className="text-brand-400" />
          <h2 className="text-sm font-bold text-theme-primary">Connection</h2>
          <DemoBadge />
        </div>
        <dl className="grid gap-3 text-sm">
          <div className="flex flex-col sm:flex-row sm:gap-4">
            <dt className="text-theme-muted w-40 shrink-0">API base URL</dt>
            <dd className="font-mono text-xs text-theme-secondary break-all">{apiUrl}</dd>
          </div>
          <div className="flex flex-col sm:flex-row sm:gap-4">
            <dt className="text-theme-muted w-40 shrink-0">Data source</dt>
            <dd className="text-theme-secondary">
              {isDemoMode
                ? 'Mock dataset (backend unreachable or VITE_DEMO_MODE=true)'
                : 'Live backend API'}
            </dd>
          </div>
        </dl>
      </section>

      <section className="card-solid rounded-xl p-6 space-y-4">
        <h2 className="text-sm font-bold text-theme-primary">Appearance</h2>
        <button
          type="button"
          onClick={toggleTheme}
          className="btn-secondary gap-2"
          aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
        >
          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
          {theme === 'dark' ? 'Light mode' : 'Dark mode'}
        </button>
      </section>

      <section className="card-solid rounded-xl p-6 space-y-3">
        <h2 className="text-sm font-bold text-theme-primary">More tools</h2>
        <div className="flex flex-wrap gap-2">
          <Link to="/health" className="btn-secondary text-xs">
            <HeartPulse size={14} /> System health
          </Link>
          <Link to="/api-docs" className="btn-secondary text-xs">
            <BookOpen size={14} /> API docs
          </Link>
          <Link to="/admin" className="btn-secondary text-xs">
            Admin panel
          </Link>
        </div>
      </section>
    </div>
  )
}
