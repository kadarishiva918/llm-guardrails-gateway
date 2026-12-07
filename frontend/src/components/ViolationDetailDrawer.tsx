import * as Dialog from '@radix-ui/react-dialog'
import { X, Clock, User, Shield } from 'lucide-react'
import type { ViolationRecord } from '@/api/gateway'
import SeverityBadge from '@/components/SeverityBadge'

interface Props {
  record: ViolationRecord | null
  onClose: () => void
}

export default function ViolationDetailDrawer({ record, onClose }: Props) {
  return (
    <Dialog.Root open={!!record} onOpenChange={open => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm" />
        <Dialog.Content
          className="fixed right-0 top-0 z-50 h-full w-full max-w-md card-solid shadow-panel flex flex-col animate-fade-in-right outline-none"
          aria-describedby={undefined}
        >
          <div className="flex items-center justify-between px-5 py-4 border-b border-theme">
            <Dialog.Title className="text-sm font-bold text-theme-primary">Violation detail</Dialog.Title>
            <Dialog.Close asChild>
              <button type="button" className="p-1.5 rounded-lg text-theme-muted hover:bg-theme-hover" aria-label="Close">
                <X size={18} />
              </button>
            </Dialog.Close>
          </div>
          {record && (
            <div className="flex-1 overflow-y-auto p-5 space-y-5 text-sm">
              <div className="flex items-center gap-2 text-theme-muted">
                <Clock size={14} />
                {new Date(record.timestamp).toLocaleString()}
              </div>
              <div className="flex items-center gap-2 text-theme-muted">
                <User size={14} />
                {record.user_id ?? 'Anonymous'}
              </div>
              <div className="flex items-center gap-2">
                <Shield size={14} className="text-brand-400" />
                <span className="capitalize font-semibold text-theme-secondary">{record.stage} stage</span>
              </div>
              <div>
                <p className="section-title mb-2">Prompt snippet</p>
                <p className="text-xs font-mono p-3 rounded-lg bg-theme-hover text-theme-secondary leading-relaxed">
                  {record.prompt_snippet}
                </p>
              </div>
              <div>
                <p className="section-title mb-2">Rules triggered</p>
                <ul className="space-y-3">
                  {record.violations.map((v, i) => (
                    <li key={i} className="p-3 rounded-lg border border-theme bg-theme-hover">
                      <div className="flex items-center gap-2 mb-1">
                        <SeverityBadge severity={v.severity} />
                        <span className="font-mono text-xs text-brand-300">{v.rule}</span>
                      </div>
                      <p className="text-xs text-theme-muted">{v.detail}</p>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
