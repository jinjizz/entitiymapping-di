import { ArrowRight, Cable, ClipboardCheck, Cpu, Globe, ShieldCheck } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'

import type { Metrics } from '@propdocs/shared/api/types'
import { cx, formatMinutes, formatNumber, formatPercent, formatRelative, titleCase } from '@propdocs/shared/lib/format'
import { Badge, STATUS_TONE } from '@propdocs/shared/ui/Badge'
import { Card, CardBody, CardHeader, Stat } from '@propdocs/shared/ui/Card'
import { docTypeLabel } from '@propdocs/shared/ui/DocType'
import { ErrorState, ProgressBar, Skeleton } from '@propdocs/shared/ui/Feedback'

import { useAccess } from '../api/access'
import { useAudit, useJobs, useMetrics, useSources } from '../api/hooks'
import { JobStatusBadge } from './JobsPage'
import { PageHeader } from '../layout/AppShell'

const FILL: Record<string, string> = { ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', info: 'bg-primary', neutral: 'bg-subtle', brand: 'bg-copper' }

function StageCard({ step, icon: Icon, title, value, caption, to }: {
  step: number; icon: LucideIcon; title: string; value: string; caption: string; to: string
}) {
  return (
    <Link to={to} className="group relative flex flex-col rounded-xl bg-surface p-5 shadow-card transition hover:ring-primary/40">
      <div className="flex items-center gap-2">
        <span className="flex size-8 items-center justify-center rounded-lg bg-primary-soft text-primary"><Icon className="size-4" aria-hidden /></span>
        <span className="text-xs font-medium text-muted">Stage {step}</span>
        <ArrowRight className="ml-auto size-4 text-subtle transition group-hover:translate-x-0.5 group-hover:text-primary" aria-hidden />
      </div>
      <p className="mt-4 text-sm font-medium text-ink">{title}</p>
      <p className="mt-1 text-2xl font-medium tracking-tight text-ink tabular">{value}</p>
      <p className="mt-1 text-xs text-muted">{caption}</p>
    </Link>
  )
}

function StatusDistribution({ metrics }: { metrics: Metrics }) {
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

function DocTypes({ metrics }: { metrics: Metrics }) {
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

export function OverviewPage() {
  const metrics = useMetrics()
  const sources = useSources()
  const jobs = useJobs(1, 6)
  const { can } = useAccess()
  const isAdmin = can('platform')
  const audit = useAudit(1, { method: 'HUMAN' }, isAdmin)
  const m = metrics.data

  if (metrics.isError) return <ErrorState error={metrics.error} onRetry={() => metrics.refetch()} />
  if (!m) return <div className="grid gap-4 md:grid-cols-4">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-32" />)}</div>

  const queue = (m.by_status.NEEDS_REVIEW ?? 0) + (m.by_status.CONFLICT ?? 0)
  const coverage = m.listed_properties ? m.properties_with_public_docs / m.listed_properties : 0
  const invariantOk = m.published_without_approval === 0
  return (
    <>
      <PageHeader title="Where every document is" description="Collected → Matched → Reviewed → Published. Nothing reaches the website without a confident match or a person's approval." />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StageCard step={1} icon={Cable} to="/connectors" title="Connect" value={formatNumber(m.documents_total)} caption={`files from ${sources.data?.length ?? '—'} sources`} />
        <StageCard step={2} icon={Cpu} to="/documents" title="Matched" value={formatPercent(m.auto_match_rate)} caption="matched confidently, no review needed" />
        <StageCard step={3} icon={ClipboardCheck} to="/review" title="Review" value={formatNumber(queue)} caption={queue ? `oldest waiting ${formatMinutes(m.review_queue_oldest_minutes)}` : 'queue is clear'} />
        <StageCard step={4} icon={Globe} to="/properties" title="Publish" value={formatNumber(m.published_documents)} caption="documents live on listings" />
      </div>

      <div className={cx('mt-4 flex items-center gap-3 rounded-xl px-5 py-3.5 text-sm ring-1', invariantOk ? 'bg-ok-soft text-ok ring-ok/20' : 'bg-bad-soft text-bad ring-bad/30')}>
        <ShieldCheck className="size-5 shrink-0" aria-hidden />
        <p className="flex-1">
          <span className="font-medium">Publication invariant {invariantOk ? 'holds' : 'VIOLATED'}:</span>{' '}
          {invariantOk ? 'every public document is accepted and of a public type.' : `${m.published_without_approval} public documents lack approval or are internal types.`}
        </p>
        <Badge tone={invariantOk ? 'ok' : 'bad'}>{m.published_without_approval} violations</Badge>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Stat label="Listing gaps" value={formatNumber(m.listing_gaps)} tone="warn" hint={`of ${formatNumber(m.listed_properties)} listed properties have no public document`} />
        <Card className="p-5">
          <p className="text-sm font-medium text-muted">Listing coverage</p>
          <p className="mt-2 text-3xl font-medium tracking-tight text-ok tabular">{formatPercent(coverage)}</p>
          <ProgressBar value={coverage} tone="ok" className="mt-3" />
          <p className="mt-2 text-xs text-muted">{formatNumber(m.properties_with_public_docs)} properties with documents</p>
        </Card>
        <Stat label="Human decisions" value={formatNumber(m.human_decisions)} tone="info" hint={`${formatNumber(m.aliases_learned)} aliases learned from corrections`} />
        <Stat label="Unreadable files" value={formatNumber(m.by_status.ERROR ?? 0)} tone="bad" hint="corrupt, truncated or not really PDFs" />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <StatusDistribution metrics={m} />
        <DocTypes metrics={m} />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-2">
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
    </>
  )
}
