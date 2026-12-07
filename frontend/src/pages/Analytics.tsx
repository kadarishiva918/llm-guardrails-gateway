/**
 * Analytics Page — time-series charts, cost trends, provider breakdown.
 * Uses Recharts for visualization.
 */
import { useState, useEffect } from 'react'
import {
  AreaChart, Area, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { TrendingUp, DollarSign, Cpu, Activity, RefreshCw } from 'lucide-react'
import { analyticsApi, type CostData, type ProviderBreakdown, type ViolationTimeseries } from '@/api/analytics'

const PROVIDER_COLORS: Record<string, string> = {
  gemini: '#4f46e5',
  openai: '#10b981',
  anthropic: '#f59e0b',
  ollama: '#06b6d4',
  mock: '#6b7280',
}

const STATUS_COLORS: Record<string, string> = {
  blocked: '#ef4444',
  fallback: '#f59e0b',
  allowed: '#10b981',
}

export default function Analytics() {
  const [days, setDays] = useState(7)
  const [costData, setCostData] = useState<CostData | null>(null)
  const [providerData, setProviderData] = useState<ProviderBreakdown | null>(null)
  const [violationsData, setViolationsData] = useState<ViolationTimeseries | null>(null)
  const [loading, setLoading] = useState(false)

  const fetchAll = async () => {
    setLoading(true)
    try {
      const [cost, provider, violations] = await Promise.all([
        analyticsApi.getCostTimeseries(days),
        analyticsApi.getProviderBreakdown(days),
        analyticsApi.getViolationsTimeseries(days, 'day'),
      ])
      setCostData(cost)
      setProviderData(provider)
      setViolationsData(violations)
    } catch (err) {
      console.error('Analytics fetch failed:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchAll() }, [days])

  // Process violations data into daily chart format
  const violationChartData = (() => {
    if (!violationsData?.data) return []
    const byDate: Record<string, Record<string, number>> = {}
    for (const row of violationsData.data) {
      const date = row.bucket.split('T')[0]
      if (!byDate[date]) byDate[date] = { blocked: 0, fallback: 0, allowed: 0 }
      byDate[date][row.status] = (byDate[date][row.status] || 0) + row.count
    }
    return Object.entries(byDate).map(([date, counts]) => ({ date, ...counts }))
  })()

  // Provider pie chart data
  const providerPieData = providerData?.data.map(p => ({
    name: p.provider,
    value: p.requests,
    cost: p.total_cost_usd,
  })) || []

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Analytics</h1>
          <p className="text-sm text-slate-500 mt-0.5">Cost trends, violation patterns, and provider breakdown</p>
        </div>
        <div className="flex items-center gap-3">
          {/* Period selector */}
          <div className="flex gap-1 p-1 rounded-lg bg-white/5 border border-white/10">
            {[7, 14, 30, 90].map(d => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
                  days === d
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {d}d
              </button>
            ))}
          </div>
          <button
            onClick={fetchAll}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs text-slate-300 bg-white/5 border border-white/10 hover:bg-white/10 transition"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* Summary KPIs */}
      {costData && (
        <div className="grid grid-cols-4 gap-4">
          {[
            { label: 'Total Requests', value: costData.total_requests.toLocaleString(), icon: Activity, color: '#6366f1' },
            { label: 'Total Tokens', value: (costData.total_tokens / 1000).toFixed(1) + 'K', icon: Cpu, color: '#06b6d4' },
            { label: 'Total Cost', value: `$${costData.total_cost_usd.toFixed(4)}`, icon: DollarSign, color: '#10b981' },
            { label: 'Providers', value: Object.keys(costData.per_provider).length, icon: TrendingUp, color: '#f59e0b' },
          ].map(({ label, value, icon: Icon, color }) => (
            <div key={label} className="card p-5">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs text-slate-500">{label}</span>
                <div
                  className="w-8 h-8 rounded-lg flex items-center justify-center"
                  style={{ background: `${color}20` }}
                >
                  <Icon size={15} style={{ color }} />
                </div>
              </div>
              <p className="text-2xl font-bold text-slate-100">{value}</p>
              <p className="text-xs text-slate-500 mt-1">Last {days} days</p>
            </div>
          ))}
        </div>
      )}

      {/* Cost Trend Chart */}
      <div className="card p-6">
        <h2 className="text-sm font-semibold text-slate-300 mb-5 flex items-center gap-2">
          <DollarSign size={15} className="text-emerald-400" />
          Daily Cost Trend (USD)
        </h2>
        {costData?.daily_timeseries && costData.daily_timeseries.length > 0 ? (
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={costData.daily_timeseries}>
              <defs>
                <linearGradient id="costGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={v => `$${v.toFixed(4)}`} width={70} />
              <Tooltip
                contentStyle={{ background: '#1e293b', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
                formatter={(v) => [`$${Number(v ?? 0).toFixed(6)}`, 'Cost']}
              />
              <Area type="monotone" dataKey="cost_usd" stroke="#10b981" fill="url(#costGrad)" strokeWidth={2} dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-[220px] flex items-center justify-center text-slate-600 text-sm">
            No cost data available for this period.
          </div>
        )}
      </div>

      {/* Violations + Provider charts side by side */}
      <div className="grid grid-cols-2 gap-6">
        {/* Violations chart */}
        <div className="card p-6">
          <h2 className="text-sm font-semibold text-slate-300 mb-5 flex items-center gap-2">
            <Activity size={15} className="text-red-400" />
            Daily Violations by Status
          </h2>
          {violationChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={violationChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#1e293b', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
                />
                <Legend iconSize={8} wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="blocked" fill="#ef4444" radius={[3, 3, 0, 0]} maxBarSize={24} />
                <Bar dataKey="fallback" fill="#f59e0b" radius={[3, 3, 0, 0]} maxBarSize={24} />
                <Bar dataKey="allowed" fill="#10b981" radius={[3, 3, 0, 0]} maxBarSize={24} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-slate-600 text-sm">No violation data.</div>
          )}
        </div>

        {/* Provider pie */}
        <div className="card p-6">
          <h2 className="text-sm font-semibold text-slate-300 mb-5 flex items-center gap-2">
            <Cpu size={15} className="text-indigo-400" />
            Provider Request Distribution
          </h2>
          {providerPieData.length > 0 ? (
            <div className="flex items-center gap-6">
              <ResponsiveContainer width="60%" height={220}>
                <PieChart>
                  <Pie
                    data={providerPieData}
                    cx="50%" cy="50%"
                    innerRadius={55} outerRadius={85}
                    paddingAngle={3}
                    dataKey="value"
                  >
                    {providerPieData.map((entry, idx) => (
                      <Cell key={idx} fill={PROVIDER_COLORS[entry.name] || '#6b7280'} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ background: '#1e293b', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
                    formatter={(v) => [`${Number(v ?? 0).toLocaleString()} req`]}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-2 flex-1">
                {providerPieData.map(p => (
                  <div key={p.name} className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <div
                        className="w-2 h-2 rounded-full"
                        style={{ background: PROVIDER_COLORS[p.name] || '#6b7280' }}
                      />
                      <span className="text-xs capitalize text-slate-300">{p.name}</span>
                    </div>
                    <div className="text-right">
                      <p className="text-xs text-slate-200 font-medium">{p.value.toLocaleString()}</p>
                      <p className="text-[10px] text-slate-500">${p.cost.toFixed(4)}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="h-[220px] flex items-center justify-center text-slate-600 text-sm">No provider data.</div>
          )}
        </div>
      </div>

      {/* Provider breakdown table */}
      {providerData && providerData.data.length > 0 && (
        <div className="card p-6">
          <h2 className="text-sm font-semibold text-slate-300 mb-4">Provider Breakdown</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left border-b border-white/5">
                  {['Provider', 'Model', 'Requests', 'Tokens', 'Cost (USD)', 'Avg Latency', 'Block Rate'].map(h => (
                    <th key={h} className="pb-2 text-xs text-slate-500 font-medium pr-4">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {providerData.data.map((row, i) => {
                  const blockRate = row.requests > 0 ? ((row.blocked / row.requests) * 100).toFixed(1) : '0.0'
                  return (
                    <tr key={i} className="border-b border-white/5 hover:bg-white/2 transition">
                      <td className="py-3 pr-4">
                        <span
                          className="px-2 py-0.5 rounded-md text-xs font-medium capitalize"
                          style={{
                            background: `${PROVIDER_COLORS[row.provider] || '#6b7280'}20`,
                            color: PROVIDER_COLORS[row.provider] || '#6b7280',
                          }}
                        >
                          {row.provider}
                        </span>
                      </td>
                      <td className="py-3 pr-4 text-slate-400 text-xs font-mono">{row.model}</td>
                      <td className="py-3 pr-4 text-slate-200">{row.requests.toLocaleString()}</td>
                      <td className="py-3 pr-4 text-slate-400">{(row.total_tokens / 1000).toFixed(1)}K</td>
                      <td className="py-3 pr-4 text-emerald-400 font-mono">${row.total_cost_usd.toFixed(6)}</td>
                      <td className="py-3 pr-4 text-slate-400">{row.avg_latency_ms.toFixed(0)}ms</td>
                      <td className="py-3 pr-4">
                        <span className={`text-xs font-semibold ${parseFloat(blockRate) > 10 ? 'text-red-400' : 'text-slate-400'}`}>
                          {blockRate}%
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
