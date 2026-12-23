import { useState } from 'react'

import { cx, formatNumber } from '@propdocs/shared/lib/format'

import type { TrendDay } from '../../api/overview'

// Two series, fixed order: the engine in the brand blue, people in copper (validated for colour-blind separation).
const SERIES = [
  { key: 'auto', label: 'Filed by the system', fill: 'bg-primary' },
  { key: 'human', label: 'Decided by a person', fill: 'bg-copper' },
] as const

const dayLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

/** Decisions per day for the last fortnight, stacked: how much the system files on its own versus with a person. */
export function DecisionsChart({ trend }: { trend: TrendDay[] }) {
  const [hover, setHover] = useState<number | null>(null)
  const [asTable, setAsTable] = useState(false)
  const max = Math.max(1, ...trend.map((d) => d.auto + d.human))
  const total = trend.reduce((sum, d) => ({ auto: sum.auto + d.auto, human: sum.human + d.human }), { auto: 0, human: 0 })
  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted">
        {SERIES.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <span className={cx('size-2.5 rounded-sm', s.fill)} aria-hidden />
            {s.label} <span className="font-medium text-ink tabular">{formatNumber(total[s.key])}</span>
          </span>
        ))}
        <button type="button" onClick={() => setAsTable((v) => !v)} className="ml-auto font-medium text-primary hover:underline">
          {asTable ? 'Show chart' : 'Show as table'}
        </button>
      </div>

      {asTable ? (
        <table className="mt-3 w-full text-sm">
          <thead className="text-left text-xs text-muted"><tr><th className="py-1.5 font-medium">Day</th>{SERIES.map((s) => <th key={s.key} className="py-1.5 text-right font-medium">{s.label}</th>)}</tr></thead>
          <tbody className="divide-y divide-line">
            {trend.map((d) => (
              <tr key={d.day}><td className="py-1.5 text-ink-2">{dayLabel(d.day)}</td><td className="text-right tabular">{d.auto}</td><td className="text-right tabular">{d.human}</td></tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="relative mt-4">
          <div className="flex h-40 items-end gap-1.5 border-b border-line" onMouseLeave={() => setHover(null)}>
            {trend.map((d, i) => {
              const sum = d.auto + d.human
              return (
                // The hit area is the full column, wider than the bar, so small days are still easy to point at.
                <div key={d.day} className="flex h-full flex-1 cursor-default flex-col justify-end" onMouseEnter={() => setHover(i)}>
                  <div className={cx('mx-auto flex w-full max-w-9 flex-col-reverse gap-0.5 transition-opacity', hover !== null && hover !== i && 'opacity-50')}
                    style={{ height: `${(sum / max) * 100}%` }}>
                    {SERIES.map((s) => d[s.key] > 0 && (
                      <div key={s.key} className={cx(s.fill, 'first:rounded-b-none last:rounded-t')} style={{ flexGrow: d[s.key] }} />
                    ))}
                  </div>
                </div>
              )
            })}
          </div>
          <div className="mt-1.5 flex justify-between text-[11px] text-subtle">
            <span>{dayLabel(trend[0].day)}</span><span>Today</span>
          </div>
          {hover !== null && (
            <div className="pointer-events-none absolute -top-2 z-10 w-44 -translate-x-1/2 -translate-y-full rounded-lg bg-surface p-2.5 text-xs shadow-pop ring-1 ring-line"
              style={{ left: `${((hover + 0.5) / trend.length) * 100}%` }}>
              <p className="font-medium text-ink">{dayLabel(trend[hover].day)}</p>
              {SERIES.map((s) => (
                <p key={s.key} className="mt-1 flex items-center gap-1.5 text-ink-2">
                  <span className={cx('size-2 rounded-sm', s.fill)} aria-hidden />
                  <span className="flex-1">{s.label}</span><span className="font-medium tabular">{trend[hover][s.key]}</span>
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
