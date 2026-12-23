import type { ReactNode } from 'react'

import type { DocStatus } from '../api/types'
import { cx } from '../lib/format'

export type Tone = 'neutral' | 'ok' | 'warn' | 'bad' | 'info' | 'brand'

/* Hairline-edged chips: a half-pixel inset ring instead of a border. */
const TONES: Record<Tone, string> = {
  neutral: 'bg-[#f3f5f9] text-ink-2 shadow-badge',
  ok: 'bg-ok-soft text-[#15803d] shadow-[inset_0_0_0_0.5px_rgb(22_163_74/0.35)]',
  warn: 'bg-warn-soft text-[#b45309] shadow-[inset_0_0_0_0.5px_rgb(217_119_6/0.35)]',
  bad: 'bg-bad-soft text-bad shadow-[inset_0_0_0_0.5px_rgb(217_45_32/0.3)]',
  info: 'bg-primary-soft text-primary shadow-[inset_0_0_0_0.5px_color-mix(in_srgb,var(--color-primary)_30%,transparent)]',
  brand: 'bg-copper-soft text-copper-dark shadow-[inset_0_0_0_0.5px_rgb(192_97_43/0.35)]',
}

const DOTS: Record<Tone, string> = {
  neutral: 'bg-subtle', ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', info: 'bg-primary', brand: 'bg-copper',
}

export function Badge({
  tone = 'neutral', dot = false, className, children,
}: { tone?: Tone; dot?: boolean; className?: string; children: ReactNode }) {
  return (
    <span
      className={cx(
        'inline-flex h-5 items-center gap-1.5 rounded-full px-2 text-[11px] leading-none font-medium whitespace-nowrap',
        TONES[tone],
        className,
      )}
    >
      {dot && <span className={cx('size-1.5 rounded-full', DOTS[tone])} aria-hidden />}
      {children}
    </span>
  )
}

export const STATUS_TONE: Record<DocStatus, Tone> = {
  NEW: 'neutral',
  EXTRACTED: 'neutral',
  ERROR: 'bad',
  AUTO_ACCEPTED: 'ok',
  NEEDS_REVIEW: 'warn',
  CONFLICT: 'bad',
  REJECTED: 'neutral',
  APPROVED: 'info',
  DISCARDED: 'neutral',
  SUPERSEDED: 'neutral',
  SOURCE_REMOVED: 'neutral',
}

/* What each status means to someone who files documents, not to the engine. */
export const STATUS_LABEL: Record<DocStatus, string> = {
  NEW: 'Not read yet',
  EXTRACTED: 'Being matched',
  ERROR: 'Cannot be read',
  AUTO_ACCEPTED: 'Filed automatically',
  NEEDS_REVIEW: 'Needs a person',
  CONFLICT: 'Conflict',
  REJECTED: 'No match found',
  APPROVED: 'Approved by a person',
  DISCARDED: 'Discarded',
  SUPERSEDED: 'Replaced by a newer one',
  SOURCE_REMOVED: 'Removed at source',
}

export function StatusBadge({ status }: { status: DocStatus }) {
  return (
    <Badge tone={STATUS_TONE[status]} dot>
      {STATUS_LABEL[status]}
    </Badge>
  )
}

export function scoreTone(score: number, autoThreshold = 0.85, reviewThreshold = 0.5): Tone {
  if (score >= autoThreshold) return 'ok'
  if (score >= reviewThreshold) return 'warn'
  return 'bad'
}

const BAR_FILL: Record<Tone, string> = {
  ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', neutral: 'bg-subtle', info: 'bg-primary', brand: 'bg-copper',
}

export function ScoreBar({ score, wide = false }: { score: number | null; wide?: boolean }) {
  if (score === null) return <span className="text-xs text-subtle">—</span>
  return (
    <div className="flex items-center gap-2">
      <div className={cx('h-1.5 overflow-hidden rounded-full bg-line', wide ? 'w-28' : 'w-16')}>
        <div
          className={cx('h-full rounded-full', BAR_FILL[scoreTone(score)])}
          style={{ width: `${Math.round(score * 100)}%` }}
        />
      </div>
      <span className="w-8 text-xs font-medium text-ink-2 tabular">{score.toFixed(2)}</span>
    </div>
  )
}
