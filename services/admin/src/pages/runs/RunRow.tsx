import { Check, ChevronDown, LoaderCircle, TriangleAlert, X } from 'lucide-react'

import { cx, formatDateTime, formatRelative } from '@propdocs/shared/lib/format'

import type { Run } from '../../api/runs'
import { RunTrack, seconds } from './RunTrack'

const ICON = {
  succeeded: { Icon: Check, tone: 'bg-ok-soft text-ok' },
  failed: { Icon: X, tone: 'bg-bad-soft text-bad' },
  running: { Icon: LoaderCircle, tone: 'bg-primary-soft text-primary' },
  attention: { Icon: TriangleAlert, tone: 'bg-warn-soft text-warn' },
}

export function startedBy(run: Run): string {
  if (run.trigger === 'SCHEDULE') return 'On schedule'
  return run.started_by ? `Started by ${run.started_by}` : 'Started by hand'
}

/** What went wrong and what to do, in the order someone needs it. */
export function Problem({ run }: { run: Run }) {
  if (!run.problem) return null
  return (
    <div className="rounded-xl bg-bad-soft p-4 text-sm" role="alert">
      <p className="font-medium text-bad">{run.problem.title}</p>
      {run.problem.detail && <p className="mt-1 break-words text-ink-2">{run.problem.detail}</p>}
      <p className="mt-2 text-ink"><span className="font-medium">What to do:</span> {run.problem.fix}</p>
    </div>
  )
}

/** Things a finished run still wants someone to see. */
export function Attention({ run }: { run: Run }) {
  const notes = run.steps.filter((s) => s.attention && s.state === 'done')
  if (!notes.length) return null
  return (
    <ul className="space-y-1.5 rounded-xl bg-warn-soft p-4 text-sm text-ink-2">
      {notes.map((s) => (
        <li key={s.key} className="flex gap-2.5"><TriangleAlert className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden /> <span className="min-w-0 break-words">{s.attention}</span></li>
      ))}
    </ul>
  )
}

export function RunRow({ run, open, onToggle }: { run: Run; open: boolean; onToggle: () => void }) {
  const { Icon, tone } = ICON[run.state === 'succeeded' && run.steps.some((s) => s.key === 'INGEST' && s.attention) ? 'attention' : run.state]
  const headline = run.state === 'running' ? 'Running now' : run.state === 'failed' ? (run.problem?.title ?? 'Failed') : run.summary || 'Finished'
  return (
    <li>
      <button type="button" onClick={onToggle} aria-expanded={open} className="flex w-full cursor-pointer items-center gap-3.5 px-4 py-3.5 text-left hover:bg-hover sm:px-5">
        <span className={cx('flex size-8 shrink-0 items-center justify-center rounded-full', tone)}>
          <Icon className={cx('size-4', run.state === 'running' && 'animate-spin')} strokeWidth={2.5} aria-hidden />
          <span className="sr-only">{run.state}</span>
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-medium text-ink">{headline}</span>
          <span className="block truncate text-[13px] text-muted">
            {run.label === 'Full run' ? '' : `${run.label} · `}{startedBy(run)}{run.seconds !== null && ` · took ${seconds(run.seconds)}`}
          </span>
        </span>
        <span className="shrink-0 text-right text-[13px] text-muted" title={formatDateTime(run.started_at)}>{formatRelative(run.started_at)}</span>
        <ChevronDown className={cx('size-4 shrink-0 text-subtle transition-transform', open && 'rotate-180')} aria-hidden />
      </button>
      {open && (
        <div className="space-y-4 border-t border-line bg-canvas/60 px-4 py-5 sm:px-5">
          {run.steps.length > 0 ? <RunTrack steps={run.steps} /> : <p className="text-sm text-muted">This run is from an earlier version, which did not record its steps.</p>}
          <Problem run={run} />
          <Attention run={run} />
          <p className="text-xs text-subtle">Run {run.id} · {formatDateTime(run.started_at)}{run.steps.some((s) => s.attempts > 1) && ` · ${run.steps.filter((s) => s.attempts > 1).map((s) => `${s.label} took ${s.attempts} tries`).join(', ')}`}</p>
        </div>
      )}
    </li>
  )
}
