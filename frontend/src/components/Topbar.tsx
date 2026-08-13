import { useLocation } from 'react-router-dom'
import { Shield } from 'lucide-react'

const PAGE_TITLES: Record<string, { title: string; subtitle: string }> = {
  '/':           { title: 'Overview',             subtitle: 'Middleware safety layer for LLMs' },
  '/gateway':    { title: 'Gateway Tester',        subtitle: 'Send prompts through the guardrails pipeline' },
  '/violations': { title: 'Audit Logs',            subtitle: 'Timeline of guardrail violations and blocks' },
  '/policy':     { title: 'Policy Engine',         subtitle: 'Active rules loaded from rules.yaml' },
  '/health':     { title: 'System Health',         subtitle: 'Live status of all gateway components' },
  '/api-docs':   { title: 'API Documentation',     subtitle: 'Interactive Swagger UI for the backend API' },
}

export default function Topbar() {
  const { pathname } = useLocation()
  const info = PAGE_TITLES[pathname] ?? { title: 'LLM Guardrails Gateway', subtitle: 'Middleware safety layer for LLMs' }

  return (
    <header
      className="fixed top-0 left-64 right-0 z-20 h-16 flex items-center px-8 gap-6"
      style={{
        background: 'rgba(10,15,30,0.85)',
        backdropFilter: 'blur(12px)',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
      }}
    >
      {/* Page title + subtitle */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2.5">
          <Shield size={15} className="text-indigo-400 flex-shrink-0" />
          <h1 className="text-sm font-bold text-white leading-tight truncate">
            {info.title}
          </h1>
          <span
            className="hidden sm:block text-[11px] px-2 py-0.5 rounded font-medium flex-shrink-0"
            style={{
              background: 'rgba(255,255,255,0.06)',
              color: '#475569',
            }}
          >
            {info.subtitle}
          </span>
        </div>
      </div>

      {/* Right — live status + version */}
      <div className="flex items-center gap-3 flex-shrink-0">
        {/* Live status pill */}
        <div
          className="flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold"
          style={{
            background: 'rgba(16,185,129,0.1)',
            border: '1px solid rgba(16,185,129,0.25)',
            color: '#34d399',
          }}
        >
          <span className="live-dot w-1.5 h-1.5" />
          Active · Monitoring
        </div>

        {/* Version */}
        <div
          className="flex items-center gap-1.5 text-xs font-mono px-3 py-1.5 rounded-full"
          style={{
            background: 'rgba(255,255,255,0.04)',
            border: '1px solid rgba(255,255,255,0.08)',
            color: '#475569',
          }}
        >
          v1.0.0
        </div>
      </div>
    </header>
  )
}
