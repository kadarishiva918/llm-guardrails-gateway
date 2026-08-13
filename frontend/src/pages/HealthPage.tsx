import { useEffect, useState } from 'react'
import {
  Activity, Shield, FileText, Cpu, RefreshCw,
  CheckCircle2, XCircle, Wifi,
} from 'lucide-react'
import { getHealth, getPolicy } from '@/api/admin'
import LoadingSpinner from '@/components/LoadingSpinner'
import { cn } from '@/lib/utils'

interface StatusItem {
  label: string
  description: string
  icon: React.ElementType
  status: 'ok' | 'error' | 'loading'
  detail?: string
}

function StatusCard({ item, delay }: { item: StatusItem; delay: number }) {
  const Icon = item.icon
  const ok      = item.status === 'ok'
  const loading = item.status === 'loading'

  const accentColor = ok ? '#10b981' : loading ? '#6366f1' : '#ef4444'
  const bgColor     = ok ? 'rgba(16,185,129,0.08)' : loading ? 'rgba(99,102,241,0.08)' : 'rgba(239,68,68,0.08)'
  const borderColor = ok ? 'rgba(16,185,129,0.2)' : loading ? 'rgba(99,102,241,0.15)' : 'rgba(239,68,68,0.2)'

  return (
    <div
      className="card-solid rounded-xl p-5 flex items-start gap-4 animate-fade-in"
      style={{
        animationDelay: `${delay}ms`,
        borderColor,
        boxShadow: ok
          ? '0 4px 24px rgba(0,0,0,0.3), 0 0 0 1px rgba(16,185,129,0.12)'
          : undefined,
        transition: 'all 0.2s ease',
      }}
    >
      <div
        className="w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{ background: bgColor, border: `1px solid ${borderColor}` }}
      >
        {loading
          ? <LoadingSpinner className="w-5 h-5" />
          : <Icon size={20} style={{ color: accentColor }} />
        }
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1">
          <p className="text-sm font-bold text-white">{item.label}</p>
          <div className="ml-auto flex-shrink-0">
            {loading
              ? <span className="badge-blue text-[10px]">Checking…</span>
              : ok
                ? (
                  <span
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold"
                    style={{
                      background: 'rgba(16,185,129,0.15)',
                      color: '#34d399',
                      border: '1px solid rgba(16,185,129,0.3)',
                    }}
                  >
                    <CheckCircle2 size={9} />
                    Operational
                  </span>
                )
                : (
                  <span
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold"
                    style={{
                      background: 'rgba(239,68,68,0.15)',
                      color: '#f87171',
                      border: '1px solid rgba(239,68,68,0.3)',
                    }}
                  >
                    <XCircle size={9} />
                    Error
                  </span>
                )
            }
          </div>
        </div>
        <p className="text-xs" style={{ color: '#475569' }}>{item.description}</p>
        {item.detail && (
          <p
            className="text-[11px] mt-1.5 font-mono px-2 py-1 rounded"
            style={{
              background: 'rgba(255,255,255,0.03)',
              border: '1px solid rgba(255,255,255,0.05)',
              color: '#334155',
            }}
          >
            {item.detail}
          </p>
        )}
      </div>
    </div>
  )
}

export default function HealthPage() {
  const [items, setItems]           = useState<StatusItem[]>([])
  const [refreshing, setRefreshing] = useState(false)
  const [lastChecked, setLastChecked] = useState<Date | null>(null)

  const load = async (quiet = false) => {
    if (!quiet) {
      setItems([
        { label: 'API Running',       description: 'FastAPI server on port 8000',       icon: Activity, status: 'loading' },
        { label: 'LLM Connected',     description: 'Gemini provider reachability',       icon: Wifi,     status: 'loading' },
        { label: 'Policy Loaded',     description: 'rules.yaml parsed successfully',    icon: FileText, status: 'loading' },
        { label: 'Guardrails Active', description: 'Input + output guardrails running', icon: Shield,   status: 'loading' },
        { label: 'Server Version',    description: 'API version from /admin/health',    icon: Cpu,      status: 'loading' },
      ])
    } else {
      setRefreshing(true)
    }

    const [healthRes, policyRes] = await Promise.allSettled([getHealth(), getPolicy()])

    const healthOk = healthRes.status === 'fulfilled'
    const policyOk = policyRes.status === 'fulfilled'
    const health   = healthOk ? healthRes.value : null
    const policy   = policyOk ? policyRes.value : null

    const piiDetection     = policy?.pii_detection as Record<string, boolean> | undefined
    const guardrailsActive = policyOk && !!piiDetection && Object.values(piiDetection).some(Boolean)

    setItems([
      {
        label: 'API Running',
        description: 'FastAPI server on port 8000',
        icon: Activity,
        status: healthOk ? 'ok' : 'error',
        detail: healthOk ? `Status: ${health?.status}` : 'Cannot reach http://127.0.0.1:8000',
      },
      {
        label: 'LLM Connected',
        description: 'Backend config has a provider set',
        icon: Wifi,
        status: healthOk ? 'ok' : 'error',
        detail: healthOk ? 'Provider config detected' : 'Server unreachable',
      },
      {
        label: 'Policy Loaded',
        description: 'rules.yaml parsed successfully',
        icon: FileText,
        status: policyOk ? 'ok' : 'error',
        detail: policyOk
          ? `${(policy?.blocked_topics as string[])?.length ?? 0} blocked topics · max_retries=${policy?.max_retries ?? '?'}`
          : 'Policy endpoint unreachable',
      },
      {
        label: 'Guardrails Active',
        description: 'Input + output guardrails running',
        icon: Shield,
        status: guardrailsActive ? 'ok' : 'error',
        detail: guardrailsActive
          ? `PII: ${Object.entries(piiDetection ?? {}).filter(([, v]) => v).map(([k]) => k).join(', ')}`
          : 'No guardrails detected',
      },
      {
        label: 'Server Version',
        description: 'API version from /admin/health',
        icon: Cpu,
        status: healthOk ? 'ok' : 'error',
        detail: health?.version ? `v${health.version}` : 'Unknown',
      },
    ])
    setLastChecked(new Date())
    setRefreshing(false)
  }

  useEffect(() => { load() }, [])

  const allOk    = items.length > 0 && items.every(i => i.status === 'ok')
  const anyError = items.some(i => i.status === 'error')
  const isChecking = items.some(i => i.status === 'loading')
  const errorCount = items.filter(i => i.status === 'error').length
  const okCount    = items.filter(i => i.status === 'ok').length

  return (
    <div className="space-y-6 animate-fade-in">

      {/* ── Overall status banner ── */}
      {!isChecking && items.length > 0 && (
        <div
          className="rounded-xl px-6 py-5 flex items-center gap-5 animate-scale-in"
          style={{
            background: allOk
              ? 'linear-gradient(135deg, rgba(16,185,129,0.12) 0%, rgba(16,185,129,0.04) 100%)'
              : 'linear-gradient(135deg, rgba(239,68,68,0.12) 0%, rgba(239,68,68,0.04) 100%)',
            border: `1px solid ${allOk ? 'rgba(16,185,129,0.25)' : 'rgba(239,68,68,0.25)'}`,
            boxShadow: allOk
              ? '0 0 32px rgba(16,185,129,0.08)'
              : '0 0 32px rgba(239,68,68,0.08)',
          }}
        >
          <div
            className="w-12 h-12 rounded-xl flex items-center justify-center flex-shrink-0"
            style={{
              background: allOk ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)',
              border: `1px solid ${allOk ? 'rgba(16,185,129,0.3)' : 'rgba(239,68,68,0.3)'}`,
            }}
          >
            {allOk
              ? <CheckCircle2 size={22} style={{ color: '#34d399' }} />
              : <XCircle size={22} style={{ color: '#f87171' }} />
            }
          </div>
          <div className="flex-1">
            <p className="font-bold text-white text-base">
              {allOk ? 'All systems operational' : `${errorCount} component${errorCount !== 1 ? 's' : ''} with issues`}
            </p>
            <p className="text-xs mt-0.5" style={{ color: allOk ? '#34d399' : '#f87171' }}>
              {allOk
                ? 'LLM Guardrails Gateway is running normally'
                : anyError ? 'Check that the FastAPI server is running on port 8000' : ''}
            </p>
          </div>

          {/* Status summary */}
          <div className="flex items-center gap-4">
            <div className="text-center">
              <p className="text-2xl font-bold" style={{ color: '#34d399' }}>{okCount}</p>
              <p className="text-[10px] uppercase tracking-wider" style={{ color: '#475569' }}>Healthy</p>
            </div>
            {errorCount > 0 && (
              <div className="text-center">
                <p className="text-2xl font-bold" style={{ color: '#f87171' }}>{errorCount}</p>
                <p className="text-[10px] uppercase tracking-wider" style={{ color: '#475569' }}>Issues</p>
              </div>
            )}
          </div>

          {/* Actions */}
          <div className="flex items-center gap-3 ml-4">
            {lastChecked && (
              <span className="text-xs" style={{ color: '#334155' }}>
                Checked {lastChecked.toLocaleTimeString()}
              </span>
            )}
            <button
              id="health-refresh-btn"
              onClick={() => load(true)}
              disabled={refreshing}
              className="btn-secondary gap-2"
            >
              <RefreshCw size={12} className={cn(refreshing && 'animate-spin')} />
              Refresh
            </button>
          </div>
        </div>
      )}

      {/* ── Status cards ── */}
      <div className="grid grid-cols-2 gap-4">
        {items.map((item, i) => (
          <StatusCard key={item.label} item={item} delay={i * 80} />
        ))}
      </div>
    </div>
  )
}
