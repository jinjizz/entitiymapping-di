import { ArrowRight, FileText, FlaskConical, Scale } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'

import { cx, formatPercent, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card, CardBody, CardHeader, Stat } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SegmentedControl } from '@propdocs/shared/ui/Form'

import { useEvaluation } from '../api/hooks'
import { useMatchers } from '../api/matching'
import { ThresholdChart } from '../components/ThresholdChart'
import { PageHeader } from '../layout/PageHeader'
import { AccuracyCard } from './model/AccuracyCard'
import { MatcherCard } from './model/MatcherCard'
import { QualityCard } from './model/QualityCard'
import { SettingsCard } from './model/SettingsCard'

// Every scored document leaves by exactly one of these doors (evaluated server-side, in this order).
const OUTCOMES = [
  { when: 'Confident, clear winner', then: 'Filed automatically', detail: 'goes on the website if it is a public type', tone: 'ok' as const },
  { when: 'Likely, but not sure enough', then: 'A person checks', detail: 'something points here, but not enough', tone: 'warn' as const },
  { when: 'It names another building of yours and does not say why', then: 'A person checks', detail: 'a landlord’s office, a comparable, or a lease for both', tone: 'warn' as const },
  { when: 'Two buildings nearly tie', then: 'A person checks', detail: 'the evidence fits both about as well', tone: 'warn' as const },
  { when: 'Two leases claim one building', then: 'Conflict', detail: 'a newer lease replaces the old one on its own', tone: 'bad' as const },
  { when: 'No good match', then: 'Set aside', detail: 'kept for the record, looked at again on later runs', tone: 'neutral' as const },
]
const TONE_RING = { ok: 'ring-ok/30 bg-ok-soft/50', warn: 'ring-warn/30 bg-warn-soft/50', bad: 'ring-bad/30 bg-bad-soft/50', neutral: 'ring-line bg-canvas' }

type Tab = 'results' | 'how' | 'settings' | 'calibration'

/** The engine as a picture: what it reads, how it scores, and the five ways a document can leave. */
function DecisionFlow() {
  return (
    <Card>
      <CardHeader title="How a document is decided" description="The same way every time. When in doubt, it asks a person." />
      <CardBody className="grid items-start gap-3 lg:grid-cols-[1fr_auto_1fr_auto_1.6fr]">
        <div className="rounded-xl bg-canvas p-4 ring-1 ring-line">
          <FileText className="size-4 text-primary" aria-hidden />
          <p className="mt-2 text-sm font-medium text-ink">1 · Read the PDF</p>
          <p className="mt-1 text-xs leading-5 text-muted">Document type, addresses, codes and dates from the text, the file name and the folder. Scans are read too.</p>
        </div>
        <ArrowRight className="mt-8 hidden size-4 text-subtle lg:block" aria-hidden />
        <div className="rounded-xl bg-canvas p-4 ring-1 ring-line">
          <Scale className="size-4 text-primary" aria-hidden />
          <p className="mt-2 text-sm font-medium text-ink">2 · Score every likely building</p>
          <p className="mt-1 text-xs leading-5 text-muted">Code, address, postcode and earlier corrections each add evidence. Only an address the document is about counts, not the landlord’s.</p>
        </div>
        <ArrowRight className="mt-8 hidden size-4 text-subtle lg:block" aria-hidden />
        <ul className="space-y-1.5">
          {OUTCOMES.map((o) => (
            <li key={o.when} className={cx('flex items-center gap-3 rounded-lg px-3 py-2 ring-1', TONE_RING[o.tone])}>
              <span className="min-w-0 flex-1 text-xs text-ink-2">{o.when}<span className="block text-[11px] text-muted">{o.detail}</span></span>
              <Badge tone={o.tone}>{o.then}</Badge>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  )
}

export function ModelPage() {
  const evaluation = useEvaluation()
  const matchers = useMatchers()
  const learnedLive = matchers.data?.models.find((m) => m.is_active)
  const data = evaluation.data
  const holdout = data?.holdout_at_live
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') as Tab | null) ?? 'results'
  return (
    <>
      <PageHeader
        title="Matching"
        description="How well PropDocs files documents on its own, and what you can change about it."
      />
      <SegmentedControl<Tab> className="mb-4" value={tab} onChange={(t) => setParams(t === 'results' ? {} : { tab: t }, { replace: true })}
        options={[{ value: 'results', label: 'Results' }, { value: 'how', label: 'How it decides' }, { value: 'settings', label: 'Settings' }, { value: 'calibration', label: 'For analysts' }]} />
      {tab === 'results' && (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <div className="space-y-4">
            <AccuracyCard />
            <MatcherCard />
          </div>
          <QualityCard />
        </div>
      )}
      {tab === 'how' && <DecisionFlow />}
      {tab === 'settings' && <div className="max-w-4xl"><SettingsCard /></div>}
      {tab === 'calibration' && (
        <>
      {learnedLive ? (
        <p className="rounded-lg bg-canvas p-4 text-sm text-ink-2 shadow-card">
          The learned matcher is live. It sets its own auto-publish threshold ({learnedLive.threshold?.toFixed(4) ?? '—'}),
          calibrated on reviewed documents and checked on documents it never saw, so this curve does not apply.
          Switch back to the rule matcher to see it.
        </p>
      ) : evaluation.isError ? (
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
        </>
      )}
    </>
  )
}
