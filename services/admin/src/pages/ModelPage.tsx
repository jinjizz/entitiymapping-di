import { FlaskConical } from 'lucide-react'

import { formatPercent, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card, CardBody, CardHeader, DefinitionList, Stat } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'

import { useEvaluation, useSettings } from '../api/hooks'
import { ThresholdChart } from '../components/ThresholdChart'
import { PageHeader } from '../layout/AppShell'

const ROUTING = [
  { band: 'Score ≥ auto threshold, clear winner', route: 'Auto-accepted (published if public type)', tone: 'ok' as const },
  { band: 'Between review and auto thresholds', route: 'Human review queue', tone: 'warn' as const },
  { band: 'Top two within ambiguity margin', route: 'Human review queue', tone: 'warn' as const },
  { band: 'Two exclusive docs on one property', route: 'Conflict (lease succession auto-resolved)', tone: 'bad' as const },
  { band: 'Below review threshold', route: 'Rejected, kept for audit', tone: 'neutral' as const },
]

function formatSetting(value: number | string | string[]): string {
  return Array.isArray(value) ? value.map(titleCase).join(', ') : String(value)
}

export function ModelPage() {
  const evaluation = useEvaluation()
  const settings = useSettings()
  const data = evaluation.data
  const holdout = data?.holdout_at_live

  return (
    <>
      <PageHeader
        title="Matching model"
        description="Deterministic, explainable scoring: blocking by code, parcel, alias and ZIP, then fuzzy address similarity. Thresholds are calibrated, not guessed."
      />
      {evaluation.isError ? (
        <ErrorState error={evaluation.error} onRetry={() => evaluation.refetch()} />
      ) : !data ? (
        <Skeleton className="h-80" />
      ) : !data.available || !data.curve ? (
        <EmptyState icon={<FlaskConical className="size-5" />} title="No labelled data yet" description="The curve is computed from labelled outcomes: ground truth in the demo, reviewer decisions in production." />
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-4">
            <Stat label="Live auto-accept threshold" value={data.current_threshold?.toFixed(2)} tone="info" hint="from configuration" />
            <Stat label="Recommended (≥ 99% precision)" value={data.recommended_threshold_at_99?.toFixed(2) ?? '—'} tone="warn" hint={`lowest safe threshold on ${data.calibration_documents} calibration docs`} />
            <Stat label="Held-out precision at live" value={holdout ? formatPercent(holdout.precision, 1) : '—'} tone="ok" hint={holdout ? `${holdout.accepted} of ${data.holdout_documents} held-out docs automated` : undefined} />
            <Stat label="Held-out automation" value={holdout ? formatPercent(holdout.recall) : '—'} hint="share of linkable held-out docs cleared without a human" />
          </div>
          <Card className="mt-4">
            <CardHeader
              title="Precision vs auto-accept threshold"
              description="Green: precision of auto-accepted matches. Blue: share of linkable documents automated. The threshold sits where misfiled documents stop surviving."
              actions={<Badge tone="warn">{titleCase(data.label_source ?? 'labels')}</Badge>}
            />
            <CardBody>
              <ThresholdChart curve={data.curve} current={data.current_threshold ?? 0.85} recommended={data.recommended_threshold_at_99 ?? null} />
              <p className="mt-3 rounded-lg bg-warn-soft p-3 text-sm text-warn">
                Labels come from a synthetic corpus designed to break the matcher. Treat these numbers as calibration, not
                a result: in week one the curve is re-derived from reviewer decisions on the real corpus.
              </p>
            </CardBody>
          </Card>
        </>
      )}
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader title="Routing policy" description="Evaluated server-side for every scored document" />
          <ul className="divide-y divide-line">
            {ROUTING.map((r) => (
              <li key={r.band} className="flex items-center justify-between gap-4 px-5 py-3 text-sm">
                <span className="text-ink-2">{r.band}</span>
                <Badge tone={r.tone}>{r.route}</Badge>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <CardHeader title="Configuration" description="Overridable per environment via PDR_* variables" />
          <CardBody>
            {settings.data ? (
              <DefinitionList items={Object.entries(settings.data).map(([k, v]) => [k, <span key={k} className="font-mono text-xs">{formatSetting(v)}</span>])} />
            ) : <Skeleton className="h-48" />}
          </CardBody>
        </Card>
      </div>
    </>
  )
}
