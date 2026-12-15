import { ChevronDown, ChevronRight, ExternalLink, Pause, Play } from 'lucide-react'
import { Fragment, useState } from 'react'

import { formatDateTime, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import type { Tone } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card, CardHeader } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SegmentedControl } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { useToast } from '@propdocs/shared/ui/Toast'

import { usePausePipeline, usePipelineRuns, usePipelines, usePipelineSteps, useRunPipeline } from '../api/pipeline'

const AIRFLOW_URL = import.meta.env.VITE_AIRFLOW_URL ?? 'http://localhost:8090'
const STATE_TONE: Record<string, Tone> = { success: 'ok', failed: 'bad', running: 'info', queued: 'neutral', upstream_failed: 'bad', skipped: 'neutral' }

const seconds = (s: number | null) => (s === null ? '—' : s < 90 ? `${Math.round(s)} s` : `${Math.round(s / 60)} min`)
const StateBadge = ({ state }: { state: string | null }) =>
  <Badge tone={STATE_TONE[state ?? ''] ?? 'neutral'} dot>{state ? titleCase(state) : 'Not started'}</Badge>

function Steps({ dagId, runId }: { dagId: string; runId: string }) {
  const steps = usePipelineSteps(dagId, runId)
  if (!steps.data) return <Skeleton className="h-8" />
  return (
    <ol className="space-y-1.5">
      {steps.data.map((s, i) => (
        <li key={s.step} className="flex items-center gap-3 text-sm">
          <span className="w-5 text-right text-xs text-subtle tabular">{i + 1}</span>
          <span className="flex-1 text-ink-2">{s.label}</span>
          {s.tries && s.tries > 1 && <span className="text-xs text-warn">{s.tries} tries</span>}
          <span className="w-16 text-right text-xs text-muted tabular">{seconds(s.duration)}</span>
          <StateBadge state={s.state} />
        </li>
      ))}
    </ol>
  )
}

/** The schedule Airflow keeps: which pipeline, how often, and every run page by page with its steps. */
export function PipelineRuns() {
  const pipelines = usePipelines()
  const [dagId, setDagId] = useState('propdocs_pipeline')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [open, setOpen] = useState<string | null>(null)
  const runs = usePipelineRuns(dagId, page, pageSize)
  const pause = usePausePipeline()
  const runNow = useRunPipeline()
  const toast = useToast()
  if (pipelines.isError) return null // Airflow is not the scheduler here: the engine's history above is the whole story.
  const current = pipelines.data?.items.find((p) => p.dag_id === dagId)

  return (
    <Card className="mt-6">
      <CardHeader
        title="Scheduled runs (Airflow)"
        description={current ? `${current.label}. ${current.paused ? 'Schedule paused: nothing new starts until you resume it.' : `Runs ${current.schedule ?? 'on its schedule'}.`}` : 'Loading the schedule…'}
        actions={current && (
          <>
            <Button size="sm" icon={<Play className="size-3.5" />} loading={runNow.isPending}
              onClick={() => runNow.mutate(dagId, {
                onSuccess: () => { setPage(1); toast.push('info', 'Run started', current.label) },
                onError: (e) => toast.push('bad', 'Could not start the run', e instanceof Error ? e.message : undefined),
              })}>Run now</Button>
            <Button size="sm" icon={current.paused ? <Play className="size-3.5" /> : <Pause className="size-3.5" />} loading={pause.isPending}
              onClick={() => pause.mutate({ dagId, paused: !current.paused }, {
                onSuccess: () => toast.push('ok', current.paused ? 'Schedule resumed' : 'Schedule paused', current.label),
                onError: (e) => toast.push('bad', 'Could not change the schedule', e instanceof Error ? e.message : undefined),
              })}>{current.paused ? 'Resume schedule' : 'Pause schedule'}</Button>
            <a href={AIRFLOW_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">Open Airflow <ExternalLink className="size-3" aria-hidden /></a>
          </>
        )}
      />
      <div className="px-5 py-3">
        <SegmentedControl
          value={dagId}
          onChange={(v) => { setDagId(v); setPage(1); setOpen(null) }}
          options={(pipelines.data?.items ?? []).map((p) => ({ value: p.dag_id, label: p.dag_id === 'propdocs_pipeline' ? 'Document pipeline' : 'Weekly learning' }))}
        />
      </div>
      {/* Page controls sit above the list, beside its filters. */}
      {runs.data && runs.data.total > 0 && (
        <Pagination className="border-b border-line px-5 py-3" page={page} pageSize={pageSize} total={runs.data.total}
          onPage={setPage} pageSizes={[10, 20, 50]} onPageSize={(size) => { setPageSize(size); setPage(1) }} />
      )}
      {runs.isError ? <div className="p-5"><ErrorState error={runs.error} onRetry={() => runs.refetch()} /></div>
        : !runs.data ? <div className="space-y-2 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-10" />)}</div>
          : runs.data.items.length === 0 ? <EmptyState title="No runs yet" description="The first scheduled run will show here." />
            : (
              <table className="w-full text-sm">
                <thead className="border-y border-line bg-canvas/60 text-left text-xs text-muted">
                  <tr><th className="px-5 py-2.5 font-medium">Run</th><th className="px-3 py-2.5 font-medium">Result</th><th className="px-3 py-2.5 text-right font-medium">Took</th><th className="px-5 py-2.5 text-right font-medium">Started</th></tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {runs.data.items.map((r) => (
                    <Fragment key={r.run_id}>
                      <tr className="cursor-pointer hover:bg-hover" onClick={() => setOpen(open === r.run_id ? null : r.run_id)}>
                        <td className="px-5 py-3">
                          <span className="inline-flex items-center gap-2 text-ink">
                            {open === r.run_id ? <ChevronDown className="size-4 text-subtle" /> : <ChevronRight className="size-4 text-subtle" />}
                            {r.run_type === 'manual' ? 'Started by hand' : 'Scheduled'}
                          </span>
                        </td>
                        <td className="px-3 py-3"><StateBadge state={r.state} /></td>
                        <td className="px-3 py-3 text-right text-xs text-muted tabular">{seconds(r.duration)}</td>
                        <td className="px-5 py-3 text-right text-xs whitespace-nowrap text-muted">{r.started_at ? formatDateTime(r.started_at) : '—'}</td>
                      </tr>
                      {open === r.run_id && <tr><td colSpan={4} className="bg-canvas/50 px-12 py-3"><Steps dagId={dagId} runId={r.run_id} /></td></tr>}
                    </Fragment>
                  ))}
                </tbody>
              </table>
            )}
    </Card>
  )
}
