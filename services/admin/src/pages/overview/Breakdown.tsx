import { Link } from 'react-router-dom'

import type { Metrics } from '@propdocs/shared/api/types'
import { cx, formatNumber, formatPercent, titleCase } from '@propdocs/shared/lib/format'
import { STATUS_TONE } from '@propdocs/shared/ui/Badge'
import { Card, CardBody, CardHeader } from '@propdocs/shared/ui/Card'
import { docTypeLabel } from '@propdocs/shared/ui/DocType'
import { ProgressBar } from '@propdocs/shared/ui/Feedback'

const FILL: Record<string, string> = { ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', info: 'bg-primary', neutral: 'bg-subtle', brand: 'bg-copper' }

export function StatusDistribution({ metrics }: { metrics: Metrics }) {
  const entries = Object.entries(metrics.by_status).sort((a, b) => b[1] - a[1])
  const total = metrics.documents_total || 1
  return (
    <Card>
      <CardHeader title="Documents by status" description={`${formatNumber(metrics.documents_total)} documents across all sources`} />
      <CardBody>
        <div className="flex h-3 overflow-hidden rounded-full bg-ink/5">
          {entries.map(([status, n]) => (
            <div key={status} title={`${titleCase(status)}: ${n}`} className={FILL[STATUS_TONE[status as keyof typeof STATUS_TONE] ?? 'neutral']} style={{ width: `${(n / total) * 100}%` }} />
          ))}
        </div>
        <ul className="mt-4 grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
          {entries.map(([status, n]) => (
            <li key={status}>
              <Link to={status === 'NEEDS_REVIEW' || status === 'CONFLICT' ? '/review' : '/documents'} className="flex items-center gap-2 rounded px-1 hover:bg-hover">
                <span className={cx('size-2 rounded-full', FILL[STATUS_TONE[status as keyof typeof STATUS_TONE] ?? 'neutral'])} aria-hidden />
                <span className="flex-1 text-ink-2">{titleCase(status)}</span>
                <span className="font-medium text-ink tabular">{formatNumber(n)}</span>
                <span className="w-10 text-right text-xs text-muted tabular">{formatPercent(n / total)}</span>
              </Link>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  )
}

export function DocTypes({ metrics }: { metrics: Metrics }) {
  const entries = Object.entries(metrics.by_doc_type).sort((a, b) => b[1] - a[1])
  const max = Math.max(1, ...entries.map(([, n]) => n))
  return (
    <Card>
      <CardHeader title="Document types" description="As classified by the PDF engine" />
      <CardBody className="space-y-2.5">
        {entries.map(([type, n]) => (
          <div key={type} className="grid grid-cols-[150px_1fr_40px] items-center gap-3 text-sm">
            <span className="truncate text-ink-2">{docTypeLabel(type)}</span>
            <ProgressBar value={n / max} tone="info" />
            <span className="text-right font-medium text-ink tabular">{n}</span>
          </div>
        ))}
      </CardBody>
    </Card>
  )
}
