import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { Play, RefreshCcw, Workflow } from 'lucide-react'

import { formatDateTime, formatNumber, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import type { Tone } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card, CardHeader } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, ProgressBar, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SegmentedControl } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAccess } from '../api/access'
import { useJobs, useStartJob, useSystem } from '../api/hooks'
import type { JobKind } from '../api/hooks'
import { PageHeader } from '../layout/AppShell'
import { PipelineRuns } from './PipelineRuns'

const JOB_TONE: Record<string, Tone> = { QUEUED: 'neutral', RUNNING: 'info', SUCCEEDED: 'ok', FAILED: 'bad' }

export function JobStatusBadge({ status }: { status: string }) {
  return <Badge tone={JOB_TONE[status] ?? 'neutral'} dot>{titleCase(status)}</Badge>
}

const JOB_KINDS: { kind: JobKind; title: string; description: string; icon: typeof Play }[] = [
  { kind: 'PIPELINE', title: 'Full run', description: 'Collect new and changed files from every source, read them, then match them to buildings.', icon: Play },
  { kind: 'INGEST', title: 'Collect files only', description: 'Pick up new, changed and removed files without matching them again.', icon: Workflow },
  { kind: 'RESOLVE', title: 'Match again', description: 'Look again at documents still waiting, using what reviewers have taught the system.', icon: RefreshCcw },
]

export function JobsPage() {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const jobs = useJobs(page, pageSize)
  const { can } = useAccess()
  const system = useSystem(can('platform'))
  const start = useStartJob()
  const toast = useToast()
  const engine = system.data?.engine
  const [params, setParams] = useSearchParams()
  const view = params.get('view') === 'scheduled' ? 'scheduled' : 'engine'

  return (
    <>
      <PageHeader
        title="Runs"
        description={engine ? `Executed by the resolver engine (${engine.mode === 'WORKER' ? `${engine.workers.filter((w) => w.alive).length} worker(s) online` : 'inline in the API process'}). ${engine.sync_interval_seconds ? `Automatic sync every ${Math.round(engine.sync_interval_seconds / 60)} min.` : ''}` : 'Pipeline runs and their progress.'}
      />
      <SegmentedControl<'engine' | 'scheduled'> className="mb-4" value={view}
        onChange={(v) => setParams(v === 'scheduled' ? { view: v } : {}, { replace: true })}
        options={[{ value: 'engine', label: 'Engine jobs' }, { value: 'scheduled', label: 'Scheduled (Airflow)' }]} />
      {view === 'scheduled' ? <PipelineRuns /> : (
      <>
      <div className="mb-4 grid gap-3 md:grid-cols-3">
        {JOB_KINDS.map(({ kind, title, description, icon: Icon }) => (
          <Card key={kind} className="flex items-start gap-3 p-4">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary-soft text-primary"><Icon className="size-4" aria-hidden /></span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-ink">{title}</p>
              <p className="mt-0.5 text-xs leading-5 text-muted">{description}</p>
            </div>
            <Button
              className="shrink-0"
              size="sm"
              variant={kind === 'PIPELINE' ? 'primary' : 'secondary'}
              disabled={start.isPending}
              onClick={() =>
                start.mutate(kind, {
                  onSuccess: (job) => toast.push('info', `Job #${job.id} queued`, title),
                  onError: (error) => toast.push('bad', 'Could not queue job', error.message),
                })
              }
            >
              Run now
            </Button>
          </Card>
        ))}
      </div>
      <Card>
        <CardHeader title="Engine work" description="Each job the engine ran, newest first. Progress updates live." />
        {/* Page controls sit above the list, beside its filters. */}
        {jobs.data && jobs.data.total > 0 && (
          <Pagination
            className="border-b border-line px-5 py-3"
            page={page}
            pageSize={pageSize}
            total={jobs.data.total}
            onPage={setPage}
            pageSizes={[10, 20, 50]}
            onPageSize={(size) => { setPageSize(size); setPage(1) }}
          />
        )}
        {jobs.isError ? (
          <div className="p-5"><ErrorState error={jobs.error} /></div>
        ) : !jobs.data ? (
          <div className="space-y-2 p-5">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-10" />)}</div>
        ) : jobs.data.items.length === 0 ? (
          <EmptyState title="No jobs yet" description="The initial load ran during bootstrap. Run a job above to see it here." />
        ) : (
          <table className="w-full text-sm">
            <thead className="border-b border-line bg-canvas/60 text-left text-xs text-muted">
              <tr>
                <th className="px-5 py-2.5 font-medium">Job</th>
                <th className="px-3 py-2.5 font-medium">Status</th>
                <th className="w-64 px-3 py-2.5 font-medium">Progress</th>
                <th className="px-3 py-2.5 font-medium">Result</th>
                <th className="px-5 py-2.5 text-right font-medium">Started</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {jobs.data.items.map((job) => (
                <tr key={job.id}>
                  <td className="px-5 py-3"><span className="font-medium text-ink">{titleCase(job.kind)}</span> <span className="text-muted">#{job.id}</span></td>
                  <td className="px-3 py-3"><JobStatusBadge status={job.status} /></td>
                  <td className="px-3 py-3">
                    <div className="flex items-center gap-2">
                      <ProgressBar className="flex-1" value={job.total ? job.done / job.total : job.status === 'SUCCEEDED' ? 1 : 0} tone={job.status === 'FAILED' ? 'bad' : job.status === 'SUCCEEDED' ? 'ok' : 'info'} />
                      <span className="w-20 text-right text-xs text-muted tabular">{formatNumber(job.done)}/{formatNumber(job.total)}</span>
                    </div>
                  </td>
                  <td className="max-w-md px-3 py-3 text-ink-2"><p className="truncate" title={job.message ?? ''}>{job.message ?? '—'}</p></td>
                  <td className="px-5 py-3 text-right text-xs whitespace-nowrap text-muted">{formatDateTime(job.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      </>
      )}
    </>
  )
}
