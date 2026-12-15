import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'

import type { Metrics } from '@propdocs/shared/api/types'
import { cx, formatNumber } from '@propdocs/shared/lib/format'

interface Step { title: string; value: number; caption: string; to: string; tone?: 'warn' | 'ok' }

/**
 * The life of a document, left to right, with the count at each step. The one branch that needs people
 * (waiting for a check) is shown under the matching step, because that is where documents leave the fast path.
 */
export function ProcessFlow({ metrics: m }: { metrics: Metrics }) {
  const s = m.by_status
  const read = m.documents_total - (s.NEW ?? 0) - (s.ERROR ?? 0)
  const waiting = (s.NEEDS_REVIEW ?? 0) + (s.CONFLICT ?? 0)
  const steps: Step[] = [
    { title: 'Collected', value: m.documents_total, caption: 'files found in the connected folders', to: '/connectors' },
    { title: 'Read', value: read, caption: `type and address taken from each PDF · ${formatNumber(s.ERROR ?? 0)} unreadable`, to: '/documents' },
    { title: 'Filed automatically', value: s.AUTO_ACCEPTED ?? 0, caption: 'a confident match, no one needed', to: '/documents' },
    { title: 'Checked by a person', value: s.APPROVED ?? 0, caption: `${formatNumber(waiting)} still waiting`, to: '/review', tone: waiting ? 'warn' : undefined },
    { title: 'On the website', value: m.published_documents, caption: 'public types only: brochures, flyers, plans, photos', to: '/properties', tone: 'ok' },
  ]
  return (
    <ol className="grid gap-2 md:grid-cols-5">
      {steps.map((step, i) => (
        <li key={step.title} className="relative">
          <Link to={step.to} className="flex h-full flex-col rounded-xl bg-canvas p-4 ring-1 ring-line transition hover:bg-hover hover:ring-primary/30">
            <span className="text-[11px] font-medium text-subtle">Step {i + 1}</span>
            <span className="mt-1 text-sm font-medium text-ink">{step.title}</span>
            <span className={cx('mt-2 text-2xl font-medium tracking-tight tabular', step.tone === 'ok' ? 'text-ok' : 'text-ink')}>{formatNumber(step.value)}</span>
            <span className={cx('mt-1 text-xs', step.tone === 'warn' ? 'font-medium text-warn' : 'text-muted')}>{step.caption}</span>
          </Link>
          {i < steps.length - 1 && (
            <ChevronRight className="absolute top-1/2 -right-2.5 z-10 hidden size-4 -translate-y-1/2 rounded-full bg-surface text-subtle ring-1 ring-line md:block" aria-hidden />
          )}
        </li>
      ))}
    </ol>
  )
}
