import { CircleAlert, Inbox, LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'

import { cx } from '../lib/format'
import type { Tone } from './Badge'

export function Spinner({ className, label = 'Loading' }: { className?: string; label?: string }) {
  return (
    <span role="status" className={cx('inline-flex items-center gap-2 text-sm text-muted', className)}>
      <LoaderCircle className="size-4 animate-spin" aria-hidden />
      {label}
    </span>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('animate-pulse rounded-md bg-[#f3f5f9]', className)} aria-hidden />
}

export function EmptyState({
  icon, title, description, action, className,
}: { icon?: ReactNode; title: string; description?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cx('flex flex-col items-center justify-center px-6 py-14 text-center', className)}>
      <div className="mb-4 flex size-11 items-center justify-center rounded-xl bg-surface text-muted shadow-bevel">
        {icon ?? <Inbox className="size-5" aria-hidden />}
      </div>
      <p className="text-sm font-medium text-ink">{title}</p>
      {description && <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof Error ? error.message : 'Something went wrong'
  return (
    <div className="flex items-start gap-3 rounded-xl bg-bad-soft p-4 text-sm text-bad shadow-[inset_0_0_0_1px_rgb(217_45_32/0.18)]" role="alert">
      <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="flex-1">
        <p className="font-medium">Could not load this data</p>
        <p className="mt-0.5 text-bad/80">{message}</p>
      </div>
      {onRetry && (
        <button type="button" onClick={onRetry} className="font-medium underline underline-offset-2">
          Retry
        </button>
      )}
    </div>
  )
}

const PROGRESS_FILL: Record<Tone, string> = {
  neutral: 'bg-subtle', ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', info: 'bg-primary', brand: 'bg-copper',
}

export function ProgressBar({
  value, tone = 'info', className,
}: { value: number; tone?: Tone; className?: string }) {
  const pct = Math.max(0, Math.min(1, value)) * 100
  return (
    <div className={cx('h-1.5 overflow-hidden rounded-full bg-ink/10', className)} role="progressbar" aria-valuenow={Math.round(pct)}>
      <div className={cx('h-full rounded-full transition-[width] duration-500', PROGRESS_FILL[tone])} style={{ width: `${pct}%` }} />
    </div>
  )
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded border border-line-strong bg-surface px-1 font-mono text-[10px] text-muted">
      {children}
    </kbd>
  )
}
