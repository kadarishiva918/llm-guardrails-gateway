import { ShieldAlert, AlertTriangle, ShieldCheck } from 'lucide-react'
import { cn } from '@/lib/utils'

interface SeverityBadgeProps {
  severity: 'high' | 'medium' | 'low' | string
  className?: string
}

const MAP = {
  high: {
    cls: 'risk-blocked',
    icon: ShieldAlert,
    dot: '#ef4444',
  },
  medium: {
    cls: 'risk-retried',
    icon: AlertTriangle,
    dot: '#f59e0b',
  },
  low: {
    cls: 'risk-passed',
    icon: ShieldCheck,
    dot: '#10b981',
  },
} as const

export default function SeverityBadge({ severity, className }: SeverityBadgeProps) {
  const cfg = MAP[severity as keyof typeof MAP]

  if (!cfg) {
    return (
      <span className={cn('badge-gray capitalize', className)}>
        {severity}
      </span>
    )
  }

  const Icon = cfg.icon

  return (
    <span className={cn(cfg.cls, 'capitalize', className)}>
      <Icon size={10} />
      {severity}
    </span>
  )
}
