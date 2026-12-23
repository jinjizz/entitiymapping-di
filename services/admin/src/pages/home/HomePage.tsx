import { ArrowRight, Play, ShieldCheck } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import type { DocStatus } from '@propdocs/shared/api/types'
import { cx, formatNumber, formatPercent, formatRelative } from '@propdocs/shared/lib/format'
import { STATUS_LABEL, STATUS_TONE } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card, CardBody, CardHeader } from '@propdocs/shared/ui/Card'
import { ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAccess } from '../../api/access'
import { useMetrics } from '../../api/hooks'
import { useOverview } from '../../api/overview'
import { useRunNow, useRuns, useSchedule } from '../../api/runs'
import { PageHeader } from '../../layout/PageHeader'
import { until } from '../runs/RunsPage'
import { RunTrack } from '../runs/RunTrack'
import { DecisionsChart } from './DecisionsChart'
import { Todo } from './Todo'

const FILL: Record<string, string> = { ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', info: 'bg-primary', neutral: 'bg-subtle', brand: 'bg-copper' }

/** One headline number: what it is, the number, and one line saying what it means. */
function Number({ label, value, note, to }: { label: string; value?: string; note?: ReactNode; to: string }) {
  return (
    <Link to={to} className="flex flex-col rounded-2xl bg-surface p-4 shadow-card transition-shadow hover:shadow-raise-active sm:p-5">
      <span className="text-sm text-muted">{label}</span>
      {value === undefined ? <Skeleton className="mt-2 h-9 w-20" /> : <span className="mt-1.5 text-[28px] leading-9 font-medium tracking-tight text-ink tabular">{value}</span>}
      <span className="mt-1 text-[13px] leading-5 text-muted">{note}</span>
    </Link>
  )
}

/** The last run at a glance; the Runs page has the rest. */
function LastRun() {
  const runs = useRuns('documents', 1, 1)
  const schedule = useSchedule()
  const run = runs.data?.items[0]
  const plan = schedule.data?.pipelines[0]
  const airflow = schedule.data?.scheduler === 'airflow'
  const when = !run ? '' : run.state === 'running' ? 'Running now' : `${run.state === 'failed' ? 'Last run failed' : 'Last run'} ${formatRelative(run.started_at)}`
  return (
    <Card>
      <CardHeader
        title={<span className="flex items-center gap-2">{airflow && <img src="/integrations/airflow.svg" alt="Airflow" className="size-4.5" />} Automatic filing</span>}
        description={[when, plan?.paused ? 'the schedule is paused' : plan?.next_run && `next ${until(plan.next_run)}`].filter(Boolean).join(' · ') || 'Nothing has run yet'}
        actions={<Link to="/jobs" className="flex items-center gap-1 text-sm font-medium text-primary hover:underline">All runs <ArrowRight className="size-4" aria-hidden /></Link>}
      />
      <CardBody>
        {!runs.data ? <Skeleton className="h-16" /> : run?.steps.length ? <RunTrack steps={run.steps} /> : <p className="text-sm text-muted">Press Run now to look for new files.</p>}
      </CardBody>
    </Card>
  )
}

/** Where every document stands, as one bar and a list that opens the documents behind each number. */
function WhereDocumentsAre({ byStatus, total }: { byStatus: Record<string, number>; total: number }) {
  const rows = Object.entries(byStatus).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]) as [DocStatus, number][]
  return (
    <Card>
      <CardHeader title={`${formatNumber(total)} documents`} description="Where each one stands" />
      <CardBody>
        <div className="flex h-2.5 gap-0.5 overflow-hidden rounded-full" aria-hidden>
          {rows.map(([status, n]) => <div key={status} className={FILL[STATUS_TONE[status]]} style={{ width: `${(n / total) * 100}%` }} />)}
        </div>
        <ul className="mt-3">
          {rows.map(([status, n]) => (
            <li key={status}>
              <Link to={`/documents?status=${status}`} className="-mx-2 flex h-9 items-center gap-2.5 rounded-lg px-2 text-sm hover:bg-hover">
                <span className={cx('size-2 rounded-full', FILL[STATUS_TONE[status]])} aria-hidden />
                <span className="flex-1 text-ink-2">{STATUS_LABEL[status]}</span>
                <span className="font-medium text-ink tabular">{formatNumber(n)}</span>
              </Link>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  )
}

/** Home: first what needs you, then how the automatic filing is doing, then the numbers. */
export function HomePage() {
  const overview = useOverview()
  const metrics = useMetrics()
  const runNow = useRunNow()
  const toast = useToast()
  const { can, user } = useAccess()
  const docs = can('matching')
  const o = overview.data
  const m = metrics.data
  if (overview.isError) return <ErrorState error={overview.error} onRetry={() => overview.refetch()} />

  const start = () => runNow.mutate('documents', {
    onSuccess: () => toast.push('info', 'Run started', 'Looking in every source for new and changed files.'),
    onError: (e) => toast.push('bad', 'Not started', e.message),
  })
  return (
    <>
      <PageHeader
        title={user?.name ? `Hello, ${user.name.split(' ')[0]}` : 'Home'}
        description="What needs you, and how the filing is going."
        actions={can('operations', 'write') && <Button icon={<Play className="size-4" />} loading={runNow.isPending} onClick={start}>Check for new files</Button>}
      />
      <Todo overview={o} />
      {o?.risk.published_without_approval === 0 && (
        <p className="mt-3 flex items-start gap-2 px-1 text-sm text-muted">
          <ShieldCheck className="mt-0.5 size-4 shrink-0 text-ok" aria-hidden /> Nothing is on the website without a confident match or a person&rsquo;s approval.
        </p>
      )}

      <div className="mt-6 grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <Number label="Filed without a person" to={docs ? '/model' : '/properties'} value={o && formatPercent(o.automation.rate)}
          note={o && `${formatNumber(o.automation.filed_automatically)} of ${formatNumber(o.automation.documents)} documents`} />
        <Number label="Listings with documents" to="/properties" value={o && (o.website.coverage === null ? '—' : formatPercent(o.website.coverage))}
          note={o && `${formatNumber(o.website.with_public_documents)} of ${formatNumber(o.website.listed)} on the website`} />
        <Number label="Documents on the website" to="/properties" value={o && formatNumber(o.website.published_documents)} note="Brochures, plans and photos" />
        <Number label="Enquiries this week" to={can('enquiries') ? '/enquiries' : '/'} value={o && formatNumber(o.website.enquiries_week)}
          note={o && (o.website.enquiries_new ? `${formatNumber(o.website.enquiries_new)} to answer` : 'All answered')} />
      </div>

      {docs && <div className="mt-4"><LastRun /></div>}

      <div className="mt-4 grid items-start gap-4 lg:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader title="Decisions, last 14 days" description="Filed by PropDocs on its own, or decided by a person" />
          <CardBody>{o ? <DecisionsChart trend={o.trend} /> : <Skeleton className="h-44" />}</CardBody>
        </Card>
        {m ? <WhereDocumentsAre byStatus={m.by_status} total={m.documents_total} /> : <Skeleton className="h-64" />}
      </div>
    </>
  )
}
