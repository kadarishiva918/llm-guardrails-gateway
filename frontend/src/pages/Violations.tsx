import { useEffect, useState } from 'react'
import {
  RefreshCw, ShieldAlert, Search, ChevronUp, ChevronDown,
  Shield, Eye, Clock, Filter,
} from 'lucide-react'
import { getViolations } from '@/api/gateway'
import type { ViolationRecord } from '@/api/gateway'
import SeverityBadge from '@/components/SeverityBadge'
import LoadingSpinner from '@/components/LoadingSpinner'
import { cn } from '@/lib/utils'
import ViolationDetailDrawer from '@/components/ViolationDetailDrawer'

const PAGE_SIZE = 8

export default function Violations() {
  const [records, setRecords]       = useState<ViolationRecord[]>([])
  const [loading, setLoading]       = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [search, setSearch]         = useState('')
  const [sortDir, setSortDir]       = useState<'asc' | 'desc'>('desc')
  const [stageFilter, setStageFilter] = useState<'all' | 'input' | 'output'>('all')
  const [severityFilter, setSeverityFilter] = useState<'all' | 'critical' | 'high' | 'medium' | 'low'>('all')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<ViolationRecord | null>(null)

  const load = async (quiet = false) => {
    if (!quiet) setLoading(true); else setRefreshing(true)
    try {
      const data = await getViolations(100)
      setRecords(data.records)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => { load() }, [])

  useEffect(() => {
    setPage(1)
  }, [search, stageFilter, severityFilter])

  const filtered = records
    .filter(r => {
      if (stageFilter !== 'all' && r.stage !== stageFilter) return false
      if (severityFilter !== 'all' && !r.violations.some(v => v.severity === severityFilter)) return false
      const q = search.toLowerCase()
      return (
        r.prompt_snippet.toLowerCase().includes(q) ||
        r.stage.toLowerCase().includes(q) ||
        (r.user_id ?? '').toLowerCase().includes(q) ||
        r.violations.some(v => v.rule.toLowerCase().includes(q))
      )
    })
    .sort((a, b) => {
      const ta = new Date(a.timestamp).getTime()
      const tb = new Date(b.timestamp).getTime()
      return sortDir === 'desc' ? tb - ta : ta - tb
    })

  const inputCount  = records.filter(r => r.stage === 'input').length
  const outputCount = records.filter(r => r.stage === 'output').length
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const pageRecords = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)

  return (
    <div className="space-y-6 animate-fade-in">

      {/* ── Stats row ── */}
      <div className="grid grid-cols-3 gap-4">
        {[
          {
            label: 'Total Violations',
            value: records.length,
            color: '#ef4444',
            bg: 'rgba(239,68,68,0.1)',
            border: 'rgba(239,68,68,0.2)',
            icon: ShieldAlert,
          },
          {
            label: 'Input Guardrail Hits',
            value: inputCount,
            color: '#f59e0b',
            bg: 'rgba(245,158,11,0.1)',
            border: 'rgba(245,158,11,0.2)',
            icon: Shield,
          },
          {
            label: 'Output Guardrail Hits',
            value: outputCount,
            color: '#6366f1',
            bg: 'rgba(99,102,241,0.1)',
            border: 'rgba(99,102,241,0.2)',
            icon: Eye,
          },
        ].map(({ label, value, color, bg, border, icon: Icon }) => (
          <div
            key={label}
            className="card-solid rounded-xl p-4 flex items-center gap-4"
          >
            <div
              className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
              style={{ background: bg, border: `1px solid ${border}` }}
            >
              <Icon size={18} style={{ color }} />
            </div>
            <div>
              <p className="text-2xl font-bold text-white">{value}</p>
              <p className="text-xs" style={{ color: '#475569' }}>{label}</p>
            </div>
          </div>
        ))}
      </div>

      {/* ── Toolbar ── */}
      <div className="flex items-center gap-3 flex-wrap">
        {/* Search */}
        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search
            size={14}
            className="absolute left-3 top-1/2 -translate-y-1/2"
            style={{ color: '#475569' }}
          />
          <input
            id="violations-search"
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search violations…"
            className="input pl-9 text-sm"
          />
        </div>

        {/* Stage filter */}
        <div
          className="flex rounded-lg overflow-hidden"
          style={{ border: '1px solid rgba(255,255,255,0.08)' }}
        >
          {(['all', 'input', 'output'] as const).map(s => (
            <button
              key={s}
              onClick={() => setStageFilter(s)}
              className={cn(
                'px-3 py-2 text-xs font-semibold capitalize transition-all duration-150',
                stageFilter === s
                  ? 'text-white'
                  : 'text-slate-500 hover:text-slate-300'
              )}
              style={stageFilter === s
                ? {
                    background: s === 'input'
                      ? 'rgba(239,68,68,0.2)'
                      : s === 'output'
                        ? 'rgba(99,102,241,0.2)'
                        : 'rgba(255,255,255,0.08)',
                    color: s === 'input' ? '#f87171' : s === 'output' ? '#818cf8' : '#f1f5f9',
                  }
                : { background: 'transparent' }
              }
            >
              <Filter size={10} className="inline mr-1" />
              {s === 'all' ? 'All' : s === 'input' ? 'Input' : 'Output'}
            </button>
          ))}
        </div>

        <select
          value={severityFilter}
          onChange={e => setSeverityFilter(e.target.value as typeof severityFilter)}
          className="input text-xs py-2 w-36"
          aria-label="Filter by severity"
        >
          <option value="all">All severities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>

        <button
          id="violations-refresh"
          onClick={() => load(true)}
          disabled={refreshing}
          className="btn-secondary gap-2"
        >
          <RefreshCw size={13} className={cn(refreshing && 'animate-spin')} />
          Refresh
        </button>

        <span className="badge-gray ml-auto text-xs">
          {filtered.length} record{filtered.length !== 1 ? 's' : ''}
        </span>
      </div>

      {/* ── Table ── */}
      <div className="card-solid rounded-xl overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <LoadingSpinner className="w-6 h-6" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-20 gap-4">
            <div
              className="w-16 h-16 rounded-2xl flex items-center justify-center"
              style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.06)' }}
            >
              <ShieldAlert size={28} style={{ color: '#1e293b' }} />
            </div>
            <div className="text-center">
              <p className="text-sm font-semibold" style={{ color: '#64748b' }}>
                {search || stageFilter !== 'all' ? 'No matching violations' : 'No violations recorded yet'}
              </p>
              <p className="text-xs mt-1" style={{ color: '#334155' }}>
                {search ? 'Try a different search term' : 'All requests are passing guardrails cleanly'}
              </p>
            </div>
          </div>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th
                  className="cursor-pointer select-none hover:text-slate-300 transition-colors w-36"
                  onClick={() => setSortDir(d => d === 'desc' ? 'asc' : 'desc')}
                >
                  <span className="flex items-center gap-1">
                    <Clock size={11} className="inline" />
                    Time
                    {sortDir === 'desc' ? <ChevronDown size={11} /> : <ChevronUp size={11} />}
                  </span>
                </th>
                <th className="w-28">User</th>
                <th className="w-24">Stage</th>
                <th className="w-44">Rule</th>
                <th className="w-28">Severity</th>
                <th>Prompt / Detail</th>
              </tr>
            </thead>
            <tbody>
              {pageRecords.map((rec, i) =>
                rec.violations.map((v, j) => (
                  <tr
                    key={`${i}-${j}`}
                    className="animate-fade-in cursor-pointer"
                    style={{ animationDelay: `${i * 25}ms` }}
                    onClick={() => setSelected(rec)}
                    onKeyDown={e => e.key === 'Enter' && setSelected(rec)}
                    tabIndex={0}
                    role="button"
                  >
                    <td className="text-xs font-mono whitespace-nowrap" style={{ color: '#475569' }}>
                      {new Date(rec.timestamp).toLocaleString('en-IN', {
                        month: 'short', day: 'numeric',
                        hour: '2-digit', minute: '2-digit',
                      })}
                    </td>
                    <td
                      className="text-xs truncate max-w-[7rem]"
                      style={{ color: '#64748b' }}
                    >
                      {rec.user_id ?? <span style={{ color: '#1e293b', fontStyle: 'italic' }}>—</span>}
                    </td>
                    <td>
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold capitalize"
                        style={rec.stage === 'input'
                          ? { background: 'rgba(239,68,68,0.15)', color: '#f87171', border: '1px solid rgba(239,68,68,0.25)' }
                          : { background: 'rgba(99,102,241,0.15)', color: '#818cf8', border: '1px solid rgba(99,102,241,0.25)' }
                        }
                      >
                        {rec.stage === 'input' ? <Shield size={9} /> : <Eye size={9} />}
                        {rec.stage}
                      </span>
                    </td>
                    <td>
                      <span
                        className="text-xs font-mono font-semibold"
                        style={{ color: '#c7d2fe' }}
                      >
                        {v.rule}
                      </span>
                    </td>
                    <td>
                      <SeverityBadge severity={v.severity} />
                    </td>
                    <td className="max-w-[280px]">
                      <span
                        className="block truncate text-xs font-mono"
                        style={{ color: '#64748b' }}
                      >
                        {rec.prompt_snippet}
                      </span>
                      <span
                        className="text-[10px] block mt-0.5 truncate"
                        style={{ color: '#334155' }}
                      >
                        {v.detail}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}
        {!loading && filtered.length > PAGE_SIZE && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-theme text-xs">
            <span className="text-theme-muted">
              Page {page} of {totalPages}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                className="btn-secondary py-1.5 px-3 text-xs"
                disabled={page <= 1}
                onClick={() => setPage(p => Math.max(1, p - 1))}
              >
                Previous
              </button>
              <button
                type="button"
                className="btn-secondary py-1.5 px-3 text-xs"
                disabled={page >= totalPages}
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>
      <ViolationDetailDrawer record={selected} onClose={() => setSelected(null)} />
    </div>
  )
}
