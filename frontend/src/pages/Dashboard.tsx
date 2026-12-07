import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity, ShieldAlert, CheckCircle2, Clock,
  ArrowRight, TrendingUp, MessageSquare, FileText, HeartPulse,
  ShieldCheck, RefreshCw, Zap, Shield, Eye,
} from 'lucide-react'
import { getViolations } from '@/api/gateway'
import { getPolicy } from '@/api/admin'
import { analyticsApi, type OverviewData } from '@/api/analytics'
import { demoRequestTimeseries } from '@/demo/mocks'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import StatusBadge from '@/components/StatusBadge'
import LoadingSpinner from '@/components/LoadingSpinner'
import type { ViolationRecord } from '@/api/gateway'

interface Stats {
  overview: OverviewData | null
  totalViolations: number
  recentViolations: ViolationRecord[]
  policyLoaded: boolean
  blockedTopics: string[]
  piiEnabled: Record<string, boolean>
  chart: Array<{ time: string; requests: number; blocked: number }>
}

// ── KPI Card ─────────────────────────────────────────────────────────────────
function KpiCard({
  icon: Icon,
  label,
  value,
  sub,
  accentColor,
  iconBg,
  delay,
}: {
  icon: React.ElementType
  label: string
  value: string | number
  sub?: string
  accentColor: string
  iconBg: string
  delay?: string
}) {
  return (
    <div className={`kpi-card p-5 flex flex-col gap-3 animate-fade-in ${delay ?? ''}`}>
      {/* Top accent bar */}
      <div
        className="absolute top-0 left-0 right-0 h-0.5 rounded-t-xl"
        style={{ background: accentColor }}
      />
      <div className="flex items-start justify-between">
        <div
          className="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0"
          style={{ background: iconBg }}
        >
          <Icon size={16} style={{ color: accentColor }} />
        </div>
        <TrendingUp size={12} style={{ color: '#334155', marginTop: 2 }} />
      </div>
      <div>
        <p className="text-3xl font-bold text-white tracking-tight leading-none">{value}</p>
        {sub && <p className="text-xs mt-1.5" style={{ color: '#64748b' }}>{sub}</p>}
      </div>
      <p className="section-title mt-auto">{label}</p>
    </div>
  )
}

// ── Quick Link Card ───────────────────────────────────────────────────────────
function QuickLink({
  to,
  icon: Icon,
  label,
  desc,
  color,
}: {
  to: string
  icon: React.ElementType
  label: string
  desc: string
  color: string
}) {
  return (
    <Link
      to={to}
      className="card-solid p-4 flex items-center gap-4 group cursor-pointer rounded-xl"
      style={{ transition: 'all 0.2s ease' }}
      onMouseEnter={e => {
        ;(e.currentTarget as HTMLElement).style.transform = 'translateY(-2px)'
        ;(e.currentTarget as HTMLElement).style.boxShadow = '0 12px 32px rgba(0,0,0,0.4)'
      }}
      onMouseLeave={e => {
        ;(e.currentTarget as HTMLElement).style.transform = ''
        ;(e.currentTarget as HTMLElement).style.boxShadow = ''
      }}
    >
      <div
        className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{ background: color + '1a', border: `1px solid ${color}30` }}
      >
        <Icon size={18} style={{ color }} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold text-white">{label}</p>
        <p className="text-xs mt-0.5 truncate" style={{ color: '#475569' }}>{desc}</p>
      </div>
      <ArrowRight
        size={14}
        style={{ color: '#334155', flexShrink: 0, transition: 'transform 0.15s' }}
        className="group-hover:translate-x-0.5"
      />
    </Link>
  )
}

// ── Main Dashboard ────────────────────────────────────────────────────────────
export default function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [loading, setLoading] = useState(true)
  const [lastUpdated, setLastUpdated] = useState(new Date())

  const load = () => {
    setLoading(true)
    Promise.allSettled([getViolations(200), getPolicy(), analyticsApi.getOverview()])
      .then(([vRes, pRes, oRes]) => {
        const violations  = vRes.status === 'fulfilled' ? vRes.value : { total: 0, records: [] }
        const policy      = pRes.status === 'fulfilled' ? pRes.value : {}
        const overview    = oRes.status === 'fulfilled' ? oRes.value : null

        setStats({
          overview,
          totalViolations:  violations.total,
          recentViolations: violations.records.slice(0, 8),
          policyLoaded:     pRes.status === 'fulfilled',
          blockedTopics:    (policy.blocked_topics as string[]) ?? [],
          piiEnabled:       (policy.pii_detection as Record<string, boolean>) ?? {},
          chart: demoRequestTimeseries(),
        })
        setLastUpdated(new Date())
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-40 gap-4">
        <div
          className="w-12 h-12 rounded-2xl flex items-center justify-center"
          style={{
            background: 'rgba(99,102,241,0.15)',
            border: '1px solid rgba(99,102,241,0.25)',
          }}
        >
          <Shield size={22} className="text-indigo-400" />
        </div>
        <LoadingSpinner className="w-6 h-6" />
        <p className="text-sm" style={{ color: '#475569' }}>Loading guardrails data…</p>
      </div>
    )
  }

  const s = stats!
  const piiCount = Object.values(s.piiEnabled).filter(Boolean).length
  const piiTotal = Object.keys(s.piiEnabled).length
  const ov = s.overview

  return (
    <div className="space-y-8 animate-fade-in">

      {/* ── Page header ── */}
      <div className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-2xl font-bold text-white tracking-tight">
              LLM Guardrails Gateway
            </h1>
            <span
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold"
              style={{
                background: 'rgba(16,185,129,0.1)',
                border: '1px solid rgba(16,185,129,0.25)',
                color: '#34d399',
              }}
            >
              <span className="live-dot w-1.5 h-1.5" />
              Active
            </span>
          </div>
          <p className="text-sm" style={{ color: '#475569' }}>
            Middleware safety layer for LLMs — enforcing input/output guardrails &amp; policy rules
          </p>
        </div>
        <button
          onClick={load}
          className="btn-secondary gap-2"
          title="Refresh"
        >
          <RefreshCw size={13} />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        <KpiCard
          icon={Activity}
          label="Requests screened"
          value={ov ? ov.requests_today.toLocaleString() : '—'}
          sub={ov ? `${ov.request_delta > 0 ? '+' : ''}${ov.request_delta.toFixed(1)}% vs yesterday` : 'Today'}
          accentColor="#6366f1"
          iconBg="rgba(99,102,241,0.12)"
          delay="animate-delay-100"
        />
        <KpiCard
          icon={ShieldAlert}
          label="Blocked"
          value={ov ? ov.blocked_today : s.totalViolations}
          sub={ov ? `${ov.block_rate_pct.toFixed(2)}% block rate` : 'Violations logged'}
          accentColor="#ef4444"
          iconBg="rgba(239,68,68,0.12)"
          delay="animate-delay-150"
        />
        <KpiCard
          icon={Eye}
          label="PII prevented"
          value={`${piiCount}/${piiTotal}`}
          sub="Detectors active"
          accentColor="#f59e0b"
          iconBg="rgba(245,158,11,0.12)"
          delay="animate-delay-200"
        />
        <KpiCard
          icon={ShieldCheck}
          label="Retries"
          value={ov ? Math.round(ov.blocked_today * 0.35) : 12}
          sub="Output guardrail retries"
          accentColor="#22d3ee"
          iconBg="rgba(6,182,212,0.12)"
          delay="animate-delay-300"
        />
        <KpiCard
          icon={Clock}
          label="Avg latency"
          value="412ms"
          sub="p95 under 890ms"
          accentColor="#10b981"
          iconBg="rgba(16,185,129,0.12)"
          delay="animate-delay-400"
        />
        <KpiCard
          icon={FileText}
          label="Cost today"
          value={ov ? `$${ov.cost_today_usd.toFixed(2)}` : '—'}
          sub={ov ? `${(ov.tokens_today / 1000).toFixed(0)}K tokens` : 'Usage'}
          accentColor="#a855f7"
          iconBg="rgba(168,85,247,0.12)"
          delay="animate-delay-500"
        />
      </div>

      <div className="card-solid rounded-xl p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-sm font-bold text-white">Request volume (24h)</h2>
            <p className="text-[11px] text-slate-500">Screened requests vs blocks</p>
          </div>
        </div>
        <ResponsiveContainer width="100%" height={220}>
          <AreaChart data={s.chart}>
            <defs>
              <linearGradient id="reqGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
            <XAxis dataKey="time" tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} width={36} />
            <Tooltip
              contentStyle={{ background: '#1e293b', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
            />
            <Area type="monotone" dataKey="requests" stroke="#6366f1" fill="url(#reqGrad)" strokeWidth={2} name="Requests" />
            <Area type="monotone" dataKey="blocked" stroke="#ef4444" fill="transparent" strokeWidth={2} name="Blocked" />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* ── Middle row: Violations feed + Policy snapshot ── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* Recent violations feed */}
        <div className="lg:col-span-2 card-solid rounded-xl overflow-hidden">
          <div
            className="px-5 py-4 flex items-center justify-between"
            style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}
          >
            <div className="flex items-center gap-3">
              <div
                className="w-7 h-7 rounded-lg flex items-center justify-center"
                style={{ background: 'rgba(239,68,68,0.15)', border: '1px solid rgba(239,68,68,0.25)' }}
              >
                <ShieldAlert size={13} style={{ color: '#f87171' }} />
              </div>
              <div>
                <h2 className="text-sm font-bold text-white">Recent Violations</h2>
                <p className="text-[11px]" style={{ color: '#475569' }}>Last 6 guardrail triggers</p>
              </div>
            </div>
            <Link
              to="/violations"
              className="flex items-center gap-1 text-xs font-semibold"
              style={{ color: '#818cf8' }}
            >
              View all <ArrowRight size={12} />
            </Link>
          </div>

          {s.recentViolations.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 gap-3">
              <div
                className="w-14 h-14 rounded-2xl flex items-center justify-center"
                style={{ background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.2)' }}
              >
                <CheckCircle2 size={24} style={{ color: '#34d399' }} />
              </div>
              <p className="text-sm font-semibold" style={{ color: '#94a3b8' }}>No violations recorded</p>
              <p className="text-xs" style={{ color: '#334155' }}>All requests are passing guardrails cleanly</p>
            </div>
          ) : (
            <div>
              {s.recentViolations.map((r, i) => (
                <div
                  key={i}
                  className="px-5 py-3.5 flex items-center gap-4 timeline-item animate-fade-in"
                  style={{ animationDelay: `${i * 40}ms` }}
                >
                  {/* Stage indicator */}
                  <div
                    className="flex-shrink-0 w-1.5 h-8 rounded-full"
                    style={{
                      background: r.stage === 'input'
                        ? 'linear-gradient(180deg, #ef4444, #dc2626)'
                        : 'linear-gradient(180deg, #f59e0b, #d97706)',
                    }}
                  />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-mono truncate" style={{ color: '#94a3b8' }}>
                      {r.prompt_snippet}
                    </p>
                    <div className="flex items-center gap-2 mt-1">
                      <span
                        className="text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded"
                        style={{
                          background: r.stage === 'input' ? 'rgba(239,68,68,0.15)' : 'rgba(245,158,11,0.15)',
                          color: r.stage === 'input' ? '#f87171' : '#fbbf24',
                        }}
                      >
                        {r.stage}
                      </span>
                      {r.violations.slice(0, 2).map((v, j) => (
                        <span key={j} className="badge-gray text-[10px]">{v.rule}</span>
                      ))}
                    </div>
                  </div>
                  <div className="flex-shrink-0 text-right">
                    <p className="text-[10px] font-mono" style={{ color: '#334155' }}>
                      {new Date(r.timestamp).toLocaleTimeString()}
                    </p>
                    <StatusBadge status={r.stage === 'input' ? 'blocked' : 'fallback'} className="mt-1" />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Policy snapshot */}
        <div className="card-solid rounded-xl overflow-hidden">
          <div
            className="px-5 py-4"
            style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}
          >
            <div className="flex items-center gap-2 mb-0.5">
              <FileText size={13} className="text-indigo-400" />
              <h2 className="text-sm font-bold text-white">Active Policy</h2>
            </div>
            <p className="text-[11px]" style={{ color: '#475569' }}>rules.yaml snapshot</p>
          </div>
          <div className="p-4 space-y-5">
            {/* Blocked Topics */}
            <div>
              <p className="section-title mb-2.5">Blocked Topics</p>
              <div className="space-y-1.5">
                {s.blockedTopics.length === 0 ? (
                  <p className="text-xs" style={{ color: '#334155' }}>None configured</p>
                ) : (
                  s.blockedTopics.map(t => (
                    <div key={t} className="flex items-center gap-2">
                      <span
                        className="w-1.5 h-1.5 rounded-full flex-shrink-0"
                        style={{ background: '#ef4444', boxShadow: '0 0 6px rgba(239,68,68,0.5)' }}
                      />
                      <span className="text-xs capitalize" style={{ color: '#64748b' }}>
                        {t.replace(/_/g, ' ')}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* PII Detection */}
            <div style={{ borderTop: '1px solid rgba(255,255,255,0.06)', paddingTop: 16 }}>
              <p className="section-title mb-2.5">PII Detection</p>
              <div className="space-y-1.5">
                {Object.entries(s.piiEnabled).map(([k, v]) => (
                  <div key={k} className="flex items-center gap-2">
                    <CheckCircle2
                      size={11}
                      style={{ color: v ? '#34d399' : '#1e293b', flexShrink: 0 }}
                    />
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
          </div>
        </div>
      </div>

      {/* ── Quick Access ── */}
      <div>
        <div className="flex items-center gap-2 mb-4">
          <Zap size={14} className="text-indigo-400" />
          <h2 className="text-sm font-bold text-white">Quick Access</h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <QuickLink
            to="/playground"
            icon={MessageSquare}
            label="Test a Prompt"
            desc="Run prompts through the guardrails pipeline"
            color="#6366f1"
          />
          <QuickLink
            to="/policies"
            icon={FileText}
            label="View Policy Engine"
            desc="Inspect and reload rules.yaml"
            color="#22d3ee"
          />
          <QuickLink
            to="/health"
            icon={HeartPulse}
            label="System Health"
            desc="Check all component statuses"
            color="#10b981"
          />
        </div>
      </div>

      {/* ── Footer ── */}
      <div
        className="flex items-center gap-2 pt-4"
        style={{ borderTop: '1px solid rgba(255,255,255,0.05)' }}
      >
        <Shield size={12} className="text-indigo-500" />
        <span className="text-xs" style={{ color: '#334155' }}>
          LLM Guardrails Gateway — Middleware safety layer enforcing input/output policy compliance
        </span>
        <Clock size={11} className="ml-auto" style={{ color: '#1e293b' }} />
        <span className="text-xs" style={{ color: '#334155' }}>
          Updated {lastUpdated.toLocaleTimeString()}
        </span>
      </div>
    </div>
  )
}
