import { ChevronLeft, ChevronRight } from 'lucide-react'

import { cx, formatNumber } from '../lib/format'

interface Props {
  page: number
  pageSize: number
  total: number
  onPage: (page: number) => void
  pageSizes?: number[]
  onPageSize?: (size: number) => void
  className?: string
}

export function Pagination({ page, pageSize, total, onPage, pageSizes, onPageSize, className }: Props) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1
  const last = Math.min(page * pageSize, total)
  const nav = 'inline-flex size-8 items-center justify-center rounded-md shadow-card-strong bg-surface text-ink-2 hover:bg-hover disabled:opacity-40 disabled:hover:bg-surface'
  return (
    <div className={cx('flex flex-wrap items-center justify-between gap-3 text-sm text-muted', className)}>
      <p className="tabular">
        <span className="font-medium text-ink">{formatNumber(first)}–{formatNumber(last)}</span> of {formatNumber(total)}
      </p>
      <div className="flex items-center gap-3">
        {pageSizes && onPageSize && (
          <label className="hidden items-center gap-2 sm:flex">
            <span>Rows</span>
            <select
              value={pageSize}
              onChange={(e) => onPageSize(Number(e.target.value))}
              className="h-8 rounded-md bg-surface px-2 text-sm text-ink shadow-card-strong"
            >
              {pageSizes.map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </label>
        )}
        <span className="tabular whitespace-nowrap">
          Page {page} of {pages}
        </span>
        <div className="flex gap-1">
          <button type="button" className={nav} disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page">
            <ChevronLeft className="size-4" />
          </button>
          <button type="button" className={nav} disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page">
            <ChevronRight className="size-4" />
          </button>
        </div>
      </div>
    </div>
  )
}
