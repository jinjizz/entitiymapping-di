import type { ReactNode } from 'react'

import { cx } from '../lib/format'
import type { Tone } from './Badge'

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return <section className={cx('rounded-2xl bg-surface shadow-card', className)}>{children}</section>
}

export function CardHeader({
  title, description, actions, className,
}: { title: ReactNode; description?: ReactNode; actions?: ReactNode; className?: string }) {
  return (
    <header className={cx('flex flex-wrap items-start justify-between gap-3 px-5 py-4 shadow-[inset_0_-1px_0_var(--color-line)]', className)}>
      <div className="min-w-0">
        <h2 className="text-[15px] leading-tight font-medium tracking-[-0.01em] text-ink">{title}</h2>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </header>
  )
}

export function CardBody({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cx('px-5 py-4', className)}>{children}</div>
}

const STAT_ACCENT: Record<Tone, string> = {
  neutral: 'text-ink', ok: 'text-ok', warn: 'text-warn', bad: 'text-bad', info: 'text-primary', brand: 'text-copper',
}

export function Stat({
  label, value, hint, tone = 'neutral', icon, className,
}: { label: string; value: ReactNode; hint?: ReactNode; tone?: Tone; icon?: ReactNode; className?: string }) {
  return (
    <Card className={cx('p-5', className)}>
      <div className="flex items-center justify-between gap-2">
        <p className="text-[13px] font-medium text-muted">{label}</p>
        {icon && <span className="text-subtle">{icon}</span>}
      </div>
      <p className={cx('mt-2 text-[28px] leading-none font-medium tracking-[-0.02em] tabular', STAT_ACCENT[tone])}>{value}</p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </Card>
  )
}

export function DefinitionList({ items, className }: { items: [string, ReactNode][]; className?: string }) {
  return (
    <dl className={cx('divide-y divide-line', className)}>
      {items.map(([term, value]) => (
        <div key={term} className="flex items-center justify-between gap-4 py-2.5 text-sm">
          <dt className="text-muted">{term}</dt>
          <dd className="text-right font-medium text-ink tabular">{value}</dd>
        </div>
      ))}
    </dl>
  )
}
