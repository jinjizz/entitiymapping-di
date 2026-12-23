import { CirclePause, CirclePlay, ExternalLink, History, Play, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { cx, formatRelative } from '@propdocs/shared/lib/format'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SegmentedControl } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAccess } from '../../api/access'
import type { PipelineKey, PipelinePlan, Run, Schedule } from '../../api/runs'
import { usePause, useRunNow, useRuns, useSchedule } from '../../api/runs'
import { PageHeader } from '../../layout/PageHeader'
import { Attention, Problem, RunRow, startedBy } from './RunRow'
import { RunTrack } from './RunTrack'

const PURPOSE: Record<PipelineKey, string> = {
  documents: 'Looks in your sources for new and changed files, matches them to properties and checks the result.',
  learning: 'Teaches the matcher from your decisions. A new version goes live only if it beats the current one.',
}

/** "in 6 min", for a time that has not come yet. */
export function until(iso: string): string {
  const minutes = Math.round((Date.parse(iso) - Date.now()) / 60_000)
  if (minutes < 1) return 'in under a minute'
  if (minutes < 60) return `in ${minutes} min`
  const hours = Math.round(minutes / 60)
  return hours < 48 ? `in ${hours} h` : `in ${Math.round(hours / 24)} days`
}

/** One line saying how things stand, the first thing read on the page. */
function headline(run: Run | undefined): { text: string; tone: string } {
  if (!run) return { text: 'Nothing has run yet', tone: 'bg-line-strong' }
  if (run.state === 'running') return { text: 'Running now', tone: 'bg-primary' }
  if (run.state === 'failed') return { text: 'The last run needs you', tone: 'bg-bad' }
  if (run.steps.some((s) => s.key === 'INGEST' && s.attention)) return { text: 'Finished, but a source was skipped', tone: 'bg-warn' }
  return { text: 'Up to date', tone: 'bg-ok' }
}

function nextLine(plan: PipelinePlan | undefined): string {
  if (!plan) return ''
  if (plan.paused) return 'The schedule is paused'
  if (plan.next_run) return `Next run ${until(plan.next_run)}`
  return plan.schedule ? `Runs ${plan.schedule}` : 'Runs when you start it'
}

function Scheduler({ schedule, plan }: { schedule: Schedule; plan: PipelinePlan | undefined }) {
  const airflow = schedule.scheduler === 'airflow'
  return (
    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 border-t border-line px-4 py-3 text-[13px] text-muted sm:px-6">
      <span className="min-w-0">
        <img src={airflow ? '/integrations/airflow.svg' : '/favicon.svg'} alt="" className="mr-2 inline size-4.5 align-[-4px]" />
        {airflow ? 'Apache Airflow keeps the schedule' : 'The PropDocs engine keeps the schedule'}
        {plan?.schedule && !plan.paused && `: ${plan.schedule}`}
      </span>
      {schedule.url && (
        <a href={schedule.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-primary hover:underline sm:ml-auto">
          Open Airflow <ExternalLink className="size-3.5" aria-hidden />
        </a>
      )}
    </div>
  )
}

/** Runs: how things stand, the last run step by step, and the history. */
export function RunsPage() {
  const [params, setParams] = useSearchParams()
  const pipeline: PipelineKey = params.get('show') === 'learning' ? 'learning' : 'documents'
  const [page, setPage] = useState(1)
  const [open, setOpen] = useState<number | null>(null)
  const newest = useRuns(pipeline, 1, 10)
  const [hideQuiet, setHideQuiet] = useState(false)
  const history = useRuns(pipeline, page, 10, true, hideQuiet)
  const schedule = useSchedule()
  const runNow = useRunNow()
  const pause = usePause()
  const toast = useToast()
  const { can } = useAccess()
  const mayAct = can('operations', 'write')

  const plan = schedule.data?.pipelines.find((p) => p.key === pipeline)
  const latest = newest.data?.items[0]
  const running = latest?.state === 'running'
  const status = headline(latest)

  const start = () => runNow.mutate(pipeline, {
    onSuccess: () => { setPage(1); toast.push('info', 'Run started', 'You can leave this page; it carries on.') },
    onError: (e) => toast.push('bad', 'Not started', e.message),
  })
  const togglePause = () => plan && pause.mutate({ pipeline, paused: !plan.paused }, {
    onSuccess: (r) => toast.push('ok', r.paused ? 'Schedule paused' : 'Schedule resumed', r.paused ? 'Nothing starts by itself until you resume it.' : undefined),
    onError: (e) => toast.push('bad', 'Not changed', e.message),
  })

  return (
    <>
      <PageHeader
        title="Runs"
        description={PURPOSE[pipeline]}
        actions={mayAct && (
          <>
            {plan && plan.paused !== null && (
              <Button icon={plan.paused ? <CirclePlay className="size-4" /> : <CirclePause className="size-4" />} loading={pause.isPending} onClick={togglePause}>
                {plan.paused ? 'Resume schedule' : 'Pause schedule'}
              </Button>
            )}
            <Button variant="primary" icon={<Play className="size-4" />} loading={runNow.isPending} disabled={running} onClick={start}>
              {running ? 'Running…' : 'Run now'}
            </Button>
          </>
        )}
      />
      <SegmentedControl<PipelineKey>
        className="mb-4"
        value={pipeline}
        onChange={(v) => { setParams(v === 'learning' ? { show: v } : {}, { replace: true }); setPage(1); setOpen(null) }}
        options={[{ value: 'documents', label: 'Documents' }, { value: 'learning', label: 'Learning' }]}
      />

      {schedule.data?.problem && (
        <p className="mb-4 flex gap-2.5 rounded-2xl bg-warn-soft px-4 py-3.5 text-sm text-ink-2" role="alert">
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden /> {schedule.data.problem}
        </p>
      )}

      <Card>
        <div className="px-4 pt-5 pb-6 sm:px-6">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h3 className="flex items-center gap-2.5 text-lg font-medium tracking-tight text-ink">
              <span className={cx('size-2.5 rounded-full', status.tone, running && 'animate-pulse')} aria-hidden /> {status.text}
            </h3>
            <p className="text-sm text-muted">
              {latest && `${startedBy(latest)}, ${formatRelative(latest.started_at)}`}
              {latest && plan && ' · '}{nextLine(plan)}
            </p>
          </div>
          <div className="mt-6">
            {newest.isError ? <ErrorState error={newest.error} onRetry={() => newest.refetch()} />
              : !newest.data ? <Skeleton className="h-20" />
                : latest?.steps.length ? <RunTrack steps={latest.steps} />
                  : <p className="text-sm text-muted">{latest ? 'Steps show here from the next run on.' : 'Press Run now to start the first one.'}</p>}
          </div>
          {latest && (latest.problem || latest.steps.some((s) => s.attention)) && (
            <div className="mt-6 space-y-3"><Problem run={latest} /><Attention run={latest} /></div>
          )}
        </div>
        {schedule.data && <Scheduler schedule={schedule.data} plan={plan} />}
      </Card>

      <div className="mt-8 mb-3 flex items-center justify-between gap-3">
        <h3 className="text-[15px] font-medium text-ink">History</h3>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={hideQuiet} onChange={(e) => { setHideQuiet(e.target.checked); setPage(1) }} className="size-4 accent-primary" />
          Hide runs with nothing new
        </label>
      </div>
      <Card className="overflow-hidden">
        {history.data?.items.length === 0 ? (
          <EmptyState icon={<History className="size-5" />} title={hideQuiet ? 'Every run found nothing new' : 'No runs yet'} description="Every run, on schedule or started by someone, is kept here." />
        ) : (
          <ul className="divide-y divide-line">
            {!history.data && Array.from({ length: 5 }, (_, i) => <li key={i} className="px-5 py-4"><Skeleton className="h-8" /></li>)}
            {history.data?.items.map((run) => (
              <RunRow key={run.id} run={run} open={open === run.id} onToggle={() => setOpen(open === run.id ? null : run.id)} />
            ))}
          </ul>
        )}
        {history.data && history.data.total > 10 && (
          <Pagination className="border-t border-line px-4 py-3 sm:px-5" page={page} pageSize={10} total={history.data.total} onPage={(p) => { setPage(p); setOpen(null) }} />
        )}
      </Card>
    </>
  )
}
