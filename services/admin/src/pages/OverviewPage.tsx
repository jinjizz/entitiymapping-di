import { ShieldCheck } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { cx, formatMinutes, formatNumber, formatPercent, formatRelative, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card, CardBody, CardHeader } from '@propdocs/shared/ui/Card'
import { ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SegmentedControl } from '@propdocs/shared/ui/Form'

import { useAccess } from '../api/access'
import { useAudit, useJobs, useMetrics } from '../api/hooks'
import { useOverview } from '../api/overview'
import { PageHeader } from '../layout/AppShell'
import { JobStatusBadge } from './JobsPage'
import { DocTypes, StatusDistribution } from './overview/Breakdown'
import { DecisionsChart } from './overview/DecisionsChart'
import { ProcessFlow } from './overview/ProcessFlow'

type Tab = 'flow' | 'documents' | 'activity'

/** One headline number: what it is, the number, and one line saying what it means for the business. */
function Kpi({ label, value, note, tone, to }: { label: string; value: string; note: ReactNode; tone?: 'ok' | 'warn' | 'bad'; to: string }) {
  return (
    <Link to={to} className="flex flex-col rounded-xl bg-surface p-5 shadow-card transition hover:ring-1 hover:ring-primary/30">
      <span className="text-[13px] font-medium text-muted">{label}</span>
      <span className={cx('mt-2 text-3xl font-medium tracking-tight tabular',
        tone === 'ok' ? 'text-ok' : tone === 'warn' ? 'text-warn' : tone === 'bad' ? 'text-bad' : 'text-ink')}>{value}</span>
      <span className="mt-1.5 text-xs leading-5 text-muted">{note}</span>
    </Link>
  )
}

export function OverviewPage() {
  const overview = useOverview()
  const metrics = useMetrics()
  const jobs = useJobs(1, 6)
  const { can } = useAccess()
  const isAdmin = can('platform')
  const audit = useAudit(1, { method: 'HUMAN' }, isAdmin)
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') as Tab | null) ?? 'flow'
  const o = overview.data
  const m = metrics.data

  if (overview.isError) return <ErrorState error={overview.error} onRetry={() => overview.refetch()} />
  if (!o || !m) return <div className="grid gap-4 md:grid-cols-4">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-32" />)}</div>

  const safe = o.risk.published_without_approval === 0
  return (
    <>
      <PageHeader title="Overview" description="How complete the website is, how much of the filing runs itself, and what is waiting on people." />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Kpi label="Listings with documents" to="/properties" tone="ok"
          value={o.website.coverage === null ? '—' : formatPercent(o.website.coverage)}
          note={<>{formatNumber(o.website.with_public_documents)} of {formatNumber(o.website.listed)} listed buildings show a brochure, plan or photo</>} />
        <Kpi label="Filed without a person" to="/matching"
          value={formatPercent(o.automation.rate)}
          note={<>{formatNumber(o.automation.filed_automatically)} of {formatNumber(o.automation.documents)} documents{o.automation.correction_rate !== null && <> · people changed {formatPercent(o.automation.correction_rate)} of the suggestions they checked</>}</>} />
        <Kpi label="Waiting for a person" to="/review" tone={o.risk.waiting_for_people ? 'warn' : 'ok'}
          value={formatNumber(o.risk.waiting_for_people)}
          note={o.risk.waiting_for_people ? <>oldest has waited {formatMinutes(o.risk.oldest_wait_minutes)}</> : 'nothing is waiting'} />
        <Kpi label="Website enquiries" to="/enquiries"
          value={formatNumber(o.website.enquiries_week)}
          note={<>this week · {formatNumber(o.website.enquiries_new)} not yet answered</>} />
      </div>

      <div className={cx('mt-4 flex items-center gap-3 rounded-xl px-5 py-3 text-sm ring-1', safe ? 'bg-ok-soft text-ok ring-ok/20' : 'bg-bad-soft text-bad ring-bad/30')}>
        <ShieldCheck className="size-5 shrink-0" aria-hidden />
        <p className="flex-1">
          <span className="font-medium">{safe ? 'Nothing is public without approval.' : 'Documents are public without approval.'}</span>{' '}
          {safe ? 'Every document on the website was matched confidently or approved by a person, and is a public type.'
            : `${o.risk.published_without_approval} need attention now.`}
        </p>
        <Badge tone={safe ? 'ok' : 'bad'}>{o.risk.published_without_approval} exceptions</Badge>
      </div>

      <div className="mt-6 flex items-center justify-between gap-3">
        <SegmentedControl<Tab> value={tab} onChange={(t) => setParams(t === 'flow' ? {} : { tab: t }, { replace: true })}
          options={[{ value: 'flow', label: 'Process' }, { value: 'documents', label: 'Documents' }, { value: 'activity', label: 'Activity' }]} />
        <span className="text-xs text-subtle">{formatNumber(o.risk.unreadable)} unreadable files ({formatPercent(o.risk.unreadable_share ?? 0)})</span>
      </div>

      <div className="mt-4">
        {tab === 'flow' && (
          <div className="space-y-4">
            <ProcessFlow metrics={m} />
            <Card>
              <CardHeader title="Decisions, last 14 days" description="Each document filed, by the system on its own or by a person after a check." />
              <CardBody><DecisionsChart trend={o.trend} /></CardBody>
            </Card>
          </div>
        )}
        {tab === 'documents' && (
          <div className="grid gap-4 xl:grid-cols-2">
            <StatusDistribution metrics={m} />
            <DocTypes metrics={m} />
          </div>
        )}
        {tab === 'activity' && (
          <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader title="Recent jobs" actions={<Link to="/jobs" className="text-sm font-medium text-primary hover:underline">All jobs</Link>} />
          <ul className="divide-y divide-line">
            {jobs.data?.items.length === 0 && <li className="px-5 py-4 text-sm text-muted">No jobs yet. The initial load ran at bootstrap.</li>}
            {jobs.data?.items.map((job) => (
              <li key={job.id} className="flex items-center gap-3 px-5 py-3 text-sm">
                <JobStatusBadge status={job.status} />
                <span className="font-medium text-ink">{titleCase(job.kind)}</span>
                <span className="min-w-0 flex-1 truncate text-muted">{job.message ?? `${job.done}/${job.total}`}</span>
                <span className="text-xs text-muted">{formatRelative(job.created_at)}</span>
              </li>
            ))}
          </ul>
        </Card>
        {isAdmin && (
        <Card>
          <CardHeader title="Recent reviewer activity" actions={<Link to="/audit" className="text-sm font-medium text-primary hover:underline">Audit log</Link>} />
          <ul className="divide-y divide-line">
            {audit.data?.items.length === 0 && <li className="px-5 py-4 text-sm text-muted">No human decisions yet.</li>}
            {audit.data?.items.slice(0, 6).map((entry) => (
              <li key={entry.id} className="flex items-center gap-3 px-5 py-3 text-sm">
                <Badge tone="info">{titleCase(entry.action)}</Badge>
                <span className="min-w-0 flex-1 truncate text-ink-2">doc #{entry.document_id} by {entry.actor}</span>
                <span className="text-xs text-muted">{formatRelative(entry.created_at)}</span>
              </li>
            ))}
          </ul>
        </Card>
        )}
          </div>
        )}
      </div>
    </>
  )
}
