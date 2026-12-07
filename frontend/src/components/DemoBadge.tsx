import { FlaskConical } from 'lucide-react'
import { useDemo } from '@/contexts/DemoContext'

export default function DemoBadge() {
  const { isDemoMode } = useDemo()
  if (!isDemoMode) return null

  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide"
      title="Showing simulated data — connect a backend via VITE_API_URL for live data"
      style={{
        background: 'rgba(245,158,11,0.12)',
        border: '1px solid rgba(245,158,11,0.35)',
        color: '#fbbf24',
      }}
    >
      <FlaskConical size={12} aria-hidden />
      Demo mode
    </span>
  )
}
