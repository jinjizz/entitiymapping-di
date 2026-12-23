import { CircleAlert, CircleCheck, TriangleAlert } from 'lucide-react'

import { cx, formatDateTime } from '@propdocs/shared/lib/format'
import { Card, CardHeader } from '@propdocs/shared/ui/Card'
import { Skeleton } from '@propdocs/shared/ui/Feedback'

import { useQuality } from '../../api/matching'

/** The latest data-quality run, in sentences. Blocking checks stop the pipeline when they fail. */
export function QualityCard() {
  const quality = useQuality()
  const data = quality.data
  return (
    <Card>
      <CardHeader
        title="Safety checks"
        description={data?.finished_at ? `Last checked ${formatDateTime(data.finished_at)}. They run at the end of every run.` : 'They run at the end of every run'}
      />
      {!data ? (
        <div className="p-5"><Skeleton className="h-40" /></div>
      ) : data.checks.length === 0 ? (
        <p className="px-5 py-6 text-sm text-muted">No checks have run yet.</p>
      ) : (
        <ul className="divide-y divide-line">
          {data.checks.map((c) => {
            const Icon = c.passed ? CircleCheck : c.severity === 'BLOCKING' ? CircleAlert : TriangleAlert
            return (
              <li key={c.key} className="flex gap-3 px-5 py-3">
                <Icon className={cx('mt-0.5 size-4 shrink-0', c.passed ? 'text-ok' : c.severity === 'BLOCKING' ? 'text-bad' : 'text-warn')} aria-hidden />
                <div>
                  <p className="text-sm font-medium text-ink">{c.title}</p>
                  <p className="text-xs text-muted">{c.detail}</p>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </Card>
  )
}
