import * as Toast from '@radix-ui/react-toast'
import { CheckCircle2, XCircle, AlertTriangle, X } from 'lucide-react'
import { cn } from '@/lib/utils'

export type ToastVariant = 'success' | 'error' | 'warning'

export interface ToastMessage {
  id: string
  title: string
  description?: string
  variant: ToastVariant
}

interface ToastProviderProps {
  toasts: ToastMessage[]
  onRemove: (id: string) => void
}

const ICONS = {
  success: CheckCircle2,
  error:   XCircle,
  warning: AlertTriangle,
}

const STYLES = {
  success: 'border-emerald-200 bg-emerald-50',
  error:   'border-red-200 bg-red-50',
  warning: 'border-orange-200 bg-orange-50',
}

const ICON_COLORS = {
  success: 'text-emerald-600',
  error:   'text-red-600',
  warning: 'text-orange-600',
}

export function ToastProvider({ toasts, onRemove }: ToastProviderProps) {
  return (
    <Toast.Provider swipeDirection="right">
      {toasts.map(t => {
        const Icon = ICONS[t.variant]
        return (
          <Toast.Root
            key={t.id}
            open
            onOpenChange={open => !open && onRemove(t.id)}
            duration={4000}
            className={cn(
              'flex items-start gap-3 p-4 rounded-xl border shadow-panel',
              'animate-fade-in',
              STYLES[t.variant],
            )}
          >
            <Icon className={cn('mt-0.5 flex-shrink-0', ICON_COLORS[t.variant])} size={16} />
            <div className="flex-1 min-w-0">
              <Toast.Title className="text-sm font-semibold text-text-primary">{t.title}</Toast.Title>
              {t.description && (
                <Toast.Description className="text-xs text-text-secondary mt-0.5">{t.description}</Toast.Description>
              )}
            </div>
            <Toast.Close
              onClick={() => onRemove(t.id)}
              className="flex-shrink-0 text-text-tertiary hover:text-text-primary transition-colors"
            >
              <X size={14} />
            </Toast.Close>
          </Toast.Root>
        )
      })}
      <Toast.Viewport />
    </Toast.Provider>
  )
}
