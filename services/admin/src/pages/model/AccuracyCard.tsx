import { Link } from 'react-router-dom'

import { formatNumber, formatPercent } from '@propdocs/shared/lib/format'
import { Card, CardBody, CardHeader } from '@propdocs/shared/ui/Card'
import { Skeleton } from '@propdocs/shared/ui/Feedback'

import { useAccuracy } from '../../api/matching'

/** How often automatic filing was right on real documents, from the random sample people double-check. */
export function AccuracyCard() {
  const { data } = useAccuracy()
  return (
    <Card>
      <CardHeader
        title="Measured on your documents"
        description={data ? `${formatPercent(data.rate)} of automatic filings are picked at random for a person to confirm` : undefined}
        actions={<Link to="/review?lane=SPOT_CHECK" className="text-sm font-medium text-primary hover:underline">Double-check</Link>}
      />
      <CardBody>
        {!data ? (
          <Skeleton className="h-20" />
        ) : data.checked === 0 ? (
          <p className="text-sm text-ink-2">
            Nobody has double-checked a filing yet. {formatNumber(data.waiting)} are waiting. Until some are, the numbers above
            are a test result, not proof about your documents.
          </p>
        ) : (
          <>
            <p className="text-3xl font-medium tracking-tight text-ink tabular">{formatPercent(data.accuracy ?? 0, 1)}</p>
            <p className="mt-1 text-sm text-ink-2">
              {formatNumber(data.right)} of {formatNumber(data.checked)} double-checked filings were right. That proves at
              least {formatPercent(data.accuracy_at_least ?? 0, 1)}; the more you check, the closer the two numbers get.
            </p>
            {data.by_matcher.length > 1 && (
              <ul className="mt-3 space-y-1 text-xs text-muted">
                {data.by_matcher.map((m) => (
                  <li key={m.version} className="flex justify-between gap-3">
                    <span className="font-mono">{m.version}</span>
                    <span className="tabular">{m.right} of {m.checked}</span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </CardBody>
    </Card>
  )
}
