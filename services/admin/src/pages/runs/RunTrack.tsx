import { Check, LoaderCircle, RotateCw, ShieldCheck, X } from 'lucide-react'
import { Fragment } from 'react'

import { cx } from '@propdocs/shared/lib/format'

import type { RunStep, StepKey, StepState } from '../../api/runs'
import { useSources } from '../../api/hooks'
import { sourceBrand } from '../../components/SourceLogo'

const RING: Record<StepState, string> = {
  waiting: 'ring-line bg-canvas',
  running: 'ring-primary/50 bg-surface shadow-[0_0_0_4px_var(--color-primary-soft)]',
  retrying: 'ring-warn/50 bg-surface shadow-[0_0_0_4px_var(--color-warn-soft)]',
  done: 'ring-line-strong bg-surface',
  failed: 'ring-bad/50 bg-surface shadow-[0_0_0_4px_var(--color-bad-soft)]',
}
const DOT: Record<StepState, string> = {
  waiting: '', running: 'bg-primary text-white', retrying: 'bg-warn text-white', done: 'bg-ok text-white', failed: 'bg-bad text-white',
}
const STATE_WORDS: Record<StepState, string> = {
  waiting: 'Waiting', running: 'Working on it', retrying: 'Failed, trying again', done: 'Done', failed: 'Failed',
}

/** What each step works with, as logos: your sources, PropDocs itself, the catalogue. */
function useStepLogos(): (key: StepKey) => string[] {
  const sources = useSources()
  const found = [...new Set((sources.data ?? []).map((s) => sourceBrand(s.kind, s.name).logo).filter((l): l is string => Boolean(l)))]
  return (key) => {
    if (key === 'INGEST') return found.length ? found.slice(0, 3) : ['/favicon.svg']
    if (key === 'CATALOG') return ['/integrations/datahub.svg']
    return ['/favicon.svg']
  }
}

function Glyph({ state }: { state: StepState }) {
  if (state === 'waiting') return null
  const Icon = { running: LoaderCircle, retrying: RotateCw, done: Check, failed: X }[state]
  return (
    <span className={cx('absolute -right-1 -bottom-1 flex size-4.5 items-center justify-center rounded-full ring-2 ring-surface', DOT[state])}>
      <Icon className={cx('size-3', state === 'running' && 'animate-spin')} strokeWidth={3} aria-hidden />
    </span>
  )
}

export function seconds(value: number | null): string {
  if (value === null) return ''
  if (value < 1) return 'under 1 s'
  if (value < 90) return `${Math.round(value)} s`
  return value < 5400 ? `${Math.round(value / 60)} min` : `${(value / 3600).toFixed(1)} h`
}

/** What the step is doing, or did, in a few words. */
export function stepWords(step: RunStep, over = false): string {
  if (over && step.state === 'waiting') return 'Not reached'
  if (step.progress) return `${step.progress.done.toLocaleString()} of ${step.progress.total.toLocaleString()}`
  return step.summary ?? STATE_WORDS[step.state]
}

/** A run as a line of steps: side by side on a wide screen, top to bottom on a phone. */
export function RunTrack({ steps }: { steps: RunStep[] }) {
  const over = steps.some((s) => s.state === 'failed')
  const logos = useStepLogos()
  return (
    <ol className="flex flex-col gap-0 md:flex-row">
      {steps.map((step, i) => (
        <Fragment key={step.key}>
          <li className="relative flex min-w-0 flex-1 gap-3.5 pb-6 last:pb-0 md:flex-col md:items-start md:gap-3 md:pr-5 md:pb-0" aria-label={`${step.label}: ${STATE_WORDS[step.state]}`}>
            {i < steps.length - 1 && (
              <span aria-hidden className={cx('absolute top-12 bottom-1 left-[21px] w-0.5 rounded-full md:top-[21px] md:right-1 md:bottom-auto md:left-[60px] md:h-0.5 md:w-auto',
                step.state === 'done' ? 'bg-ok/50' : 'bg-line')} />
            )}
            <span className={cx('relative flex h-11 min-w-11 shrink-0 items-center justify-center rounded-xl px-1.5 ring-1 transition-shadow', RING[step.state], step.state === 'waiting' && 'opacity-60')}>
              {step.key === 'QUALITY' ? <ShieldCheck className="size-6 text-ink-2" strokeWidth={1.75} aria-hidden /> : (
                <span className="flex gap-1">
                  {logos(step.key).slice(0, 2).map((src, _, all) => (
                    <img key={src} src={src} alt="" className={cx('object-contain', all.length > 1 ? 'size-[18px]' : 'size-6')} />
                  ))}
                </span>
              )}
              <Glyph state={step.state} />
            </span>
            <span className="min-w-0 pt-0.5 md:pt-0">
              <span className="block text-sm font-medium text-ink">{step.label}</span>
              <span className={cx('mt-0.5 block text-[13px] leading-5', step.state === 'failed' ? 'text-bad' : step.state === 'retrying' ? 'text-warn' : 'text-muted')}>
                {stepWords(step, over)}
              </span>
              {step.progress && (
                <span className="mt-2 block h-1.5 max-w-40 overflow-hidden rounded-full bg-line">
                  <span className="block h-full rounded-full bg-primary transition-[width] duration-500" style={{ width: `${Math.max(3, (step.progress.done / step.progress.total) * 100)}%` }} />
                </span>
              )}
            </span>
          </li>
        </Fragment>
      ))}
    </ol>
  )
}
