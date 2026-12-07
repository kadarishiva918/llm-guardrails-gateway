import { useEffect, useState } from 'react'
import {
  RefreshCw, CheckCircle2, AlertTriangle, RotateCcw,
  FileCode2, ToggleLeft, ToggleRight, Shield, ChevronRight,
} from 'lucide-react'
import { getPolicy, reloadPolicy } from '@/api/admin'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAppToast } from '@/App'
import { cn } from '@/lib/utils'

// ── YAML syntax highlighter (dark theme) ─────────────────────────────────────
function highlightYaml(text: string): React.ReactNode[] {
  return text.split('\n').map((line, i) => {
    const trimmed = line.trimStart()
    const indent  = line.length - trimmed.length
    const pad     = ' '.repeat(indent)

    let content: React.ReactNode

    if (trimmed.startsWith('#')) {
      content = <span className="token-comment">{line}</span>
    } else if (trimmed.startsWith('- ')) {
      const val = trimmed.slice(2)
      content = (
        <>{pad}<span style={{ color: '#484f58' }}>- </span>
          <span className="token-value">{val}</span></>
      )
    } else if (trimmed.includes(':')) {
      const colonIdx = trimmed.indexOf(':')
      const key = trimmed.slice(0, colonIdx)
      const rest = trimmed.slice(colonIdx + 1)
      const isTopLevel = indent === 0

      const valTrimmed = rest.trim()
      let valueNode: React.ReactNode = rest

      if (valTrimmed === 'true' || valTrimmed === 'false') {
        valueNode = <><span style={{ color: '#484f58' }}>: </span><span className="token-bool">{valTrimmed}</span></>
      } else if (/^\d+(\.\d+)?$/.test(valTrimmed)) {
        valueNode = <><span style={{ color: '#484f58' }}>: </span><span className="token-number">{valTrimmed}</span></>
      } else if (valTrimmed.startsWith('"')) {
        valueNode = <><span style={{ color: '#484f58' }}>: </span><span className="token-string">{valTrimmed}</span></>
      } else if (valTrimmed === '') {
        valueNode = <span style={{ color: '#484f58' }}>:</span>
      } else {
        valueNode = <><span style={{ color: '#484f58' }}>: </span><span className="token-value">{valTrimmed}</span></>
      }

      content = (
        <>{pad}
          <span className={cn('token-key', isTopLevel && 'font-bold')}>{key}</span>
          {valueNode}
        </>
      )
    } else {
      content = <span style={{ color: '#8b949e' }}>{line}</span>
    }

    return (
      <div
        key={i}
        className="flex hover:bg-white/[0.02] rounded transition-colors"
      >
        <span
          className="select-none w-10 text-right pr-4 leading-6 flex-shrink-0 font-mono text-xs"
          style={{ color: '#30363d' }}
        >
          {i + 1}
        </span>
        <span className="text-xs leading-6 font-mono flex-1">{content}</span>
      </div>
    )
  })
}

// ── Convert policy JSON to YAML-ish text ─────────────────────────────────────
function policyToYaml(policy: Record<string, unknown>): string {
  const lines: string[] = []
  const indent = (n: number) => '  '.repeat(n)

  for (const [key, val] of Object.entries(policy)) {
    if (Array.isArray(val)) {
      lines.push(`${key}:`)
      val.forEach(item => {
        if (typeof item === 'object') {
          lines.push(`${indent(1)}- ${JSON.stringify(item)}`)
        } else {
          lines.push(`${indent(1)}- "${item}"`)
        }
      })
    } else if (typeof val === 'object' && val !== null) {
      lines.push(`${key}:`)
      for (const [k2, v2] of Object.entries(val as Record<string, unknown>)) {
        lines.push(`${indent(1)}${k2}: ${v2}`)
      }
    } else if (typeof val === 'string') {
      lines.push(`${key}: "${val}"`)
    } else {
      lines.push(`${key}: ${val}`)
    }
    lines.push('')
  }
  return lines.join('\n').trimEnd()
}

// ── Form view — non-engineer friendly ────────────────────────────────────────
function FormView({
  policy,
  onChange,
}: {
  policy: Record<string, unknown>
  onChange: (next: Record<string, unknown>) => void
}) {
  const blockedTopics = (policy.blocked_topics as string[]) ?? []
  const piiDetection  = (policy.pii_detection as Record<string, boolean>) ?? {}
  const maxRetries    = policy.max_retries as number ?? 1
  const fallbackMsg   = policy.fallback_message as string ?? ''
  const [topicDraft, setTopicDraft] = useState('')

  const togglePii = (key: string) => {
    onChange({
      ...policy,
      pii_detection: { ...piiDetection, [key]: !piiDetection[key] },
    })
  }

  const removeTopic = (topic: string) => {
    onChange({
      ...policy,
      blocked_topics: blockedTopics.filter(t => t !== topic),
    })
  }

  const addTopic = () => {
    const t = topicDraft.trim().toLowerCase().replace(/\s+/g, '_')
    if (!t || blockedTopics.includes(t)) return
    onChange({ ...policy, blocked_topics: [...blockedTopics, t] })
    setTopicDraft('')
  }

  return (
    <div className="p-5 space-y-6">
      {/* Blocked Topics */}
      <div>
        <div className="flex items-center gap-2 mb-3">
          <div
            className="w-6 h-6 rounded flex items-center justify-center"
            style={{ background: 'rgba(239,68,68,0.15)' }}
          >
            <AlertTriangle size={12} style={{ color: '#f87171' }} />
          </div>
          <p className="text-xs font-bold text-white uppercase tracking-wider">Blocked Topics</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {blockedTopics.length === 0 ? (
            <p className="text-xs" style={{ color: '#334155' }}>None configured</p>
          ) : (
            blockedTopics.map(t => (
              <button
                key={t}
                type="button"
                onClick={() => removeTopic(t)}
                className="risk-blocked capitalize text-xs"
                title="Remove topic"
              >
                {t.replace(/_/g, ' ')} ×
              </button>
            ))
          )}
        </div>
        <div className="flex gap-2 mt-3">
          <input
            value={topicDraft}
            onChange={e => setTopicDraft(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addTopic())}
            placeholder="Add blocked topic"
            className="flex-1 text-xs px-3 py-2 rounded-lg bg-theme-hover border border-theme text-theme-secondary"
          />
          <button type="button" className="btn-secondary text-xs" onClick={addTopic}>
            Add
          </button>
        </div>
      </div>

      {/* PII Detection toggles */}
      <div style={{ borderTop: '1px solid rgba(255,255,255,0.06)', paddingTop: 20 }}>
        <div className="flex items-center gap-2 mb-3">
          <div
            className="w-6 h-6 rounded flex items-center justify-center"
            style={{ background: 'rgba(99,102,241,0.15)' }}
          >
            <Shield size={12} style={{ color: '#818cf8' }} />
          </div>
          <p className="text-xs font-bold text-white uppercase tracking-wider">PII Detection</p>
        </div>
        <div className="space-y-2">
          {Object.entries(piiDetection).map(([k, v]) => (
            <button
              key={k}
              type="button"
              onClick={() => togglePii(k)}
              className="w-full flex items-center justify-between py-2 px-3 rounded-lg text-left"
              style={{ background: 'rgba(255,255,255,0.02)', border: '1px solid rgba(255,255,255,0.04)' }}
            >
              <div className="flex items-center gap-2">
                <CheckCircle2
                  size={13}
                  style={{ color: v ? '#34d399' : '#1e293b' }}
                />
                <span className="text-sm capitalize" style={{ color: '#94a3b8' }}>
                  {k.replace(/_/g, ' ')}
                </span>
              </div>
              {v
                ? <ToggleRight size={22} style={{ color: '#34d399' }} />
                : <ToggleLeft size={22} style={{ color: '#1e293b' }} />
              }
            </button>
          ))}
        </div>
      </div>

      {/* Retry & Fallback */}
      <div style={{ borderTop: '1px solid rgba(255,255,255,0.06)', paddingTop: 20 }}>
        <div className="flex items-center gap-2 mb-3">
          <div
            className="w-6 h-6 rounded flex items-center justify-center"
            style={{ background: 'rgba(6,182,212,0.15)' }}
          >
            <RotateCcw size={12} style={{ color: '#22d3ee' }} />
          </div>
          <p className="text-xs font-bold text-white uppercase tracking-wider">Retry &amp; Fallback</p>
        </div>
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm" style={{ color: '#64748b' }}>Max retries allowed</span>
            <span className="badge-cyan font-bold">{maxRetries}</span>
          </div>
          <div>
            <span className="text-xs block mb-1.5" style={{ color: '#475569' }}>Fallback response message</span>
            <p
              className="text-xs leading-relaxed p-3 rounded-lg font-mono"
              style={{
                background: 'rgba(255,255,255,0.03)',
                border: '1px solid rgba(255,255,255,0.06)',
                color: '#64748b',
              }}
            >
              {fallbackMsg.slice(0, 200)}{fallbackMsg.length > 200 ? '…' : ''}
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Main PolicyViewer ─────────────────────────────────────────────────────────
export default function PolicyViewer() {
  const [policy,    setPolicy]    = useState<Record<string, unknown> | null>(null)
  const [loading,   setLoading]   = useState(true)
  const [reloading, setReloading] = useState(false)
  const [viewMode,  setViewMode]  = useState<'code' | 'form'>('code')
  const addToast = useAppToast()

  const load = async () => {
    setLoading(true)
    try {
      const p = await getPolicy()
      setPolicy(p)
    } catch {
      addToast('Failed to load policy', 'error')
    } finally {
      setLoading(false)
    }
  }

  const doReload = async () => {
    setReloading(true)
    try {
      const r = await reloadPolicy()
      if (r.success) {
        addToast('Policy reloaded successfully', 'success', r.message)
        await load()
      } else {
        addToast('Policy reload failed', 'error', r.message)
      }
    } catch {
      addToast('Failed to reach server', 'error')
    } finally {
      setReloading(false)
    }
  }

  useEffect(() => { load() }, [])

  const yamlText = policy ? policyToYaml(policy) : ''
  const lineCount = yamlText.split('\n').length

  return (
    <div className="space-y-6 animate-fade-in">

      {/* ── Action bar ── */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="flex-1 min-w-0">
          <p className="text-xs" style={{ color: '#475569' }}>
            Viewing live policy from{' '}
            <code
              className="px-1.5 py-0.5 rounded font-mono text-[11px]"
              style={{
                background: 'rgba(255,255,255,0.06)',
                border: '1px solid rgba(255,255,255,0.08)',
                color: '#818cf8',
              }}
            >
              app/policy/rules.yaml
            </code>
          </p>
        </div>

        {/* View mode toggle */}
        <div
          className="flex rounded-lg overflow-hidden"
          style={{ border: '1px solid rgba(255,255,255,0.08)' }}
        >
          <button
            onClick={() => setViewMode('code')}
            className={cn(
              'flex items-center gap-1.5 px-3 py-2 text-xs font-semibold transition-all',
              viewMode === 'code'
                ? 'text-white'
                : 'text-slate-500 hover:text-slate-300'
            )}
            style={viewMode === 'code'
              ? { background: 'rgba(99,102,241,0.2)', color: '#818cf8' }
              : { background: 'transparent' }
            }
          >
            <FileCode2 size={12} />
            YAML View
          </button>
          <button
            onClick={() => setViewMode('form')}
            className={cn(
              'flex items-center gap-1.5 px-3 py-2 text-xs font-semibold transition-all',
              viewMode === 'form'
                ? 'text-white'
                : 'text-slate-500 hover:text-slate-300'
            )}
            style={viewMode === 'form'
              ? { background: 'rgba(6,182,212,0.15)', color: '#22d3ee' }
              : { background: 'transparent' }
            }
          >
            <ToggleRight size={12} />
            Form View
          </button>
        </div>

        <button
          id="policy-reload-btn"
          onClick={doReload}
          disabled={reloading || loading}
          className="btn-primary gap-2 disabled:opacity-50"
        >
          {reloading ? <LoadingSpinner className="w-3.5 h-3.5" /> : <RefreshCw size={13} />}
          {reloading ? 'Reloading…' : 'Reload Policy'}
        </button>
      </div>

      {/* ── Summary cards ── */}
      {policy && !loading && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {/* Blocked topics */}
          <div className="card-solid rounded-xl p-4">
            <div className="flex items-center gap-2 mb-3">
              <AlertTriangle size={13} style={{ color: '#f87171' }} />
              <p className="section-title">Blocked Topics</p>
            </div>
            <div className="space-y-1.5">
              {((policy.blocked_topics as string[]) ?? []).map(t => (
                <div key={t} className="flex items-center gap-2">
                  <span
                    className="w-1 h-1 rounded-full flex-shrink-0"
                    style={{ background: '#ef4444' }}
                  />
                  <span className="text-xs capitalize" style={{ color: '#64748b' }}>
                    {t.replace(/_/g, ' ')}
                  </span>
                </div>
              ))}
              {((policy.blocked_topics as string[]) ?? []).length === 0 && (
                <p className="text-xs" style={{ color: '#334155' }}>None configured</p>
              )}
            </div>
          </div>

          {/* PII detection */}
          <div className="card-solid rounded-xl p-4">
            <div className="flex items-center gap-2 mb-3">
              <Shield size={13} className="text-indigo-400" />
              <p className="section-title">PII Detection</p>
            </div>
            <div className="space-y-1.5">
              {Object.entries((policy.pii_detection as Record<string, boolean>) ?? {}).map(([k, v]) => (
                <div key={k} className="flex items-center gap-2">
                  <CheckCircle2 size={11} style={{ color: v ? '#34d399' : '#1e293b' }} />
                  <span className="text-xs capitalize flex-1" style={{ color: '#64748b' }}>
                    {k.replace(/_/g, ' ')}
                  </span>
                  <span
                    className="text-[10px] font-bold"
                    style={{ color: v ? '#34d399' : '#1e293b' }}
                  >
                    {v ? 'ON' : 'OFF'}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Retry + fallback */}
          <div className="card-solid rounded-xl p-4">
            <div className="flex items-center gap-2 mb-3">
              <RotateCcw size={13} style={{ color: '#22d3ee' }} />
              <p className="section-title">Retry &amp; Fallback</p>
            </div>
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs" style={{ color: '#64748b' }}>Max retries</span>
                <span className="badge-cyan font-bold">{String(policy.max_retries ?? 1)}</span>
              </div>
              <div>
                <span className="text-xs block mb-1" style={{ color: '#475569' }}>Fallback message</span>
                <p className="text-xs leading-relaxed" style={{ color: '#334155' }}>
                  {String(policy.fallback_message ?? '').slice(0, 80)}…
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ── Code / Form viewer ── */}
      <div className="code-panel">
        {/* macOS-style header */}
        <div className="code-panel-header flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex gap-1.5">
              <span className="w-3 h-3 rounded-full" style={{ background: '#ff5f57' }} />
              <span className="w-3 h-3 rounded-full" style={{ background: '#febc2e' }} />
              <span className="w-3 h-3 rounded-full" style={{ background: '#28c840' }} />
            </div>
            <span className="text-xs font-mono" style={{ color: '#484f58' }}>
              rules.yaml
            </span>
            {viewMode === 'form' && (
              <span
                className="px-2 py-0.5 rounded-full text-[10px] font-semibold"
                style={{ background: 'rgba(6,182,212,0.15)', color: '#22d3ee', border: '1px solid rgba(6,182,212,0.25)' }}
              >
                Form View
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {viewMode === 'code' && (
              <span className="text-[10px] font-mono" style={{ color: '#30363d' }}>
                {lineCount} lines
              </span>
            )}
            <span
              className="px-2 py-0.5 rounded text-[10px] font-semibold"
              style={{ background: 'rgba(255,255,255,0.04)', color: '#484f58' }}
            >
              {viewMode === 'form' ? 'editable (local)' : 'read-only'}
            </span>
            <ChevronRight size={12} style={{ color: '#30363d' }} />
          </div>
        </div>

        {/* Content */}
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <LoadingSpinner className="w-6 h-6" />
          </div>
        ) : viewMode === 'code' ? (
          <div
            className="overflow-auto max-h-[520px] p-4 select-text"
            style={{ background: '#0d1117' }}
          >
            {highlightYaml(yamlText)}
          </div>
        ) : (
          <div
            className="overflow-auto max-h-[520px]"
            style={{ background: '#0d1117' }}
          >
            {policy && <FormView policy={policy} onChange={setPolicy} />}
          </div>
        )}
      </div>
    </div>
  )
}
