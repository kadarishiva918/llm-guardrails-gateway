import { CheckCircle2, XCircle, AlertTriangle, Info } from 'lucide-react'
import { cn } from '@/lib/utils'

interface StatusBadgeProps {
  status: 'allowed' | 'blocked' | 'fallback' | string
  className?: string
}

const CONFIG = {
  allowed: {
    cls: 'risk-passed',
    icon: CheckCircle2,
    label: 'Allowed',
  },
  blocked: {
    cls: 'risk-blocked',
    icon: XCircle,
    label: 'Blocked',
  },
  fallback: {
    cls: 'risk-retried',
    icon: AlertTriangle,
    label: 'Fallback',
  },
} as const

export default function StatusBadge({ status, className }: StatusBadgeProps) {
  const cfg = CONFIG[status as keyof typeof CONFIG] ?? {
    cls: 'badge-gray',
    icon: Info,
    label: status,
  }
  const Icon = cfg.icon

  return (
    <span className={cn(cfg.cls, className)}>
      <Icon size={11} />
      {cfg.label}
    </span>
  )
}
