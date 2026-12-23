import { Check, FileSearch, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'

import type { DocumentRow, Page } from '@propdocs/shared/api/types'
import { cx, formatNumber, formatRelative } from '@propdocs/shared/lib/format'
import { StatusBadge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'
import { EmptyState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { Checkbox } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useBulk } from '../api/hooks'
import type { BulkAction } from '../api/hooks'
import { ScoreBandBadge } from './Evidence'
import { SourceLogo } from './SourceLogo'

export const PAGE_SIZES = [25, 50, 100]

interface Props {
  data: Page<DocumentRow> | undefined
  loading: boolean
  selectedId: number | null
  onOpen: (id: number) => void
  onPage: (page: number) => void
  onPageSize: (size: number) => void
  emptyTitle?: string
}

function BulkBar({ ids, onDone }: { ids: number[]; onDone: () => void }) {
  const bulk = useBulk()
  const toast = useToast()
  const run = (action: BulkAction) =>
    bulk.mutate(
      { ids, action },
      {
        onSuccess: (result) => {
          const verb = action === 'APPROVE' ? 'approved' : 'discarded'
          toast.push(result.failed.length ? 'info' : 'ok', `${result.done.length} document${result.done.length === 1 ? '' : 's'} ${verb}`,
            result.failed.length ? `${result.failed.length} skipped: ${result.failed[0].error}` : undefined)
          onDone()
        },
        onError: (error) => toast.push('bad', 'Bulk action failed', error.message),
      },
    )
  return (
    <div className="flex animate-fade-in flex-wrap items-center gap-3 border-b border-primary/20 bg-primary-soft px-4 py-2.5 text-sm">
      <span className="font-medium text-primary-dark tabular">{ids.length} selected</span>
      <span className="text-primary-dark/80">Approve files each one under its suggested property.</span>
      <div className="flex gap-2 sm:ml-auto">
        <Button size="sm" variant="success" icon={<Check className="size-3.5" />} loading={bulk.isPending} onClick={() => run('APPROVE')}>
          Approve
        </Button>
        <Button size="sm" variant="danger" icon={<Trash2 className="size-3.5" />} disabled={bulk.isPending} onClick={() => run('DISCARD')}>
          Discard
        </Button>
      </div>
    </div>
  )
}

const GRID = 'grid grid-cols-[1.25rem_minmax(0,1fr)] gap-x-3 gap-y-1.5 md:grid-cols-[1.25rem_minmax(0,1.35fr)_minmax(0,1fr)_11.5rem_5.5rem] md:gap-4'

/** Where the document is filed, or where PropDocs would file it. The two must never look the same. */
function Where({ row }: { row: DocumentRow }) {
  const filed = row.filed_under[0]
  const address = filed?.address ?? row.top_property_address
  if (!address || row.status === 'ERROR' || row.status === 'DISCARDED') return <span className="hidden text-sm text-subtle md:block">—</span>
  return (
    <span className="min-w-0 text-sm">
      <span className={cx('block truncate', filed ? 'text-ink' : 'text-muted')} title={address}>{filed ? address : `Maybe ${address}`}</span>
      <span className="block truncate font-mono text-xs text-muted">{filed?.property_code ?? row.top_property_code}{row.filed_under.length > 1 && ` and ${row.filed_under.length - 1} more`}</span>
    </span>
  )
}

export function DocumentsTable({ data, loading, selectedId, onOpen, onPage, onPageSize, emptyTitle }: Props) {
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const rows = data?.items ?? []
  const pageIds = rows.map((r) => r.id)
  const selectedOnPage = pageIds.filter((id) => selected.has(id))

  useEffect(() => {
    setSelected(new Set())
  }, [data?.page, data?.page_size, data?.total])

  const toggle = (id: number, on: boolean) =>
    setSelected((prev) => {
      const next = new Set(prev)
      if (on) next.add(id)
      else next.delete(id)
      return next
    })

  return (
    <div className="overflow-hidden rounded-2xl bg-surface shadow-card">
      {selected.size > 0 && <BulkBar ids={[...selected]} onDone={() => setSelected(new Set())} />}
      {/* Page controls sit above the list, beside its filters. */}
      {data && data.total > 0 && (
        <Pagination
          className="border-b border-line px-4 py-3"
          page={data.page}
          pageSize={data.page_size}
          total={data.total}
          onPage={onPage}
          pageSizes={PAGE_SIZES}
          onPageSize={onPageSize}
        />
      )}
      {loading && !data && <div className="space-y-3 p-5">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-10" />)}</div>}
      {rows.length > 0 && (
        <div className={cx(GRID, 'hidden border-b border-line px-4 py-2 text-xs font-medium text-muted md:grid')}>
          <Checkbox
            label="Select all on this page"
            checked={selectedOnPage.length === rows.length}
            indeterminate={selectedOnPage.length > 0 && selectedOnPage.length < rows.length}
            onChange={(on) => setSelected(on ? new Set([...selected, ...pageIds]) : new Set([...selected].filter((id) => !pageIds.includes(id))))}
          />
          <span>Document</span><span>Property</span><span>Status</span><span className="text-right">Updated</span>
        </div>
      )}
      <ul className="divide-y divide-line">
        {rows.map((row) => (
          <li key={row.id} className={cx(GRID, 'relative items-center px-4 py-3 transition-colors', row.id === selectedId ? 'bg-primary-soft/60' : selected.has(row.id) ? 'bg-primary-soft/30' : 'hover:bg-hover')}>
            <span className="relative z-10 row-span-3 self-start pt-2.5 md:row-span-1 md:self-center md:pt-0">
              <Checkbox label={`Select ${row.file_name}`} checked={selected.has(row.id)} onChange={(on) => toggle(row.id, on)} />
            </span>
            <span className="flex min-w-0 items-center gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-canvas text-ink-2 shadow-tile" title={docTypeLabel(row.doc_type)}>
                <DocTypeIcon docType={row.doc_type} className="size-4.5" />
              </span>
              <span className="min-w-0">
                {/* The button covers the whole row, so anywhere on it opens the document. */}
                <button type="button" onClick={() => onOpen(row.id)} title={row.file_name}
                  className="block max-w-full cursor-pointer truncate text-left text-sm font-medium text-ink after:absolute after:inset-0">{row.file_name}</button>
                <span className="flex items-center gap-1.5 text-[13px] text-muted" title={`${row.source_name} / ${row.folder}`}>
                  <SourceLogo name={row.source_name} className="size-4" /> <span className="truncate">{docTypeLabel(row.doc_type)} · {row.folder || row.source_name}</span>
                </span>
              </span>
            </span>
            <Where row={row} />
            <span className="flex flex-wrap items-center gap-1.5">
              <StatusBadge status={row.status} />
              {row.status === 'NEEDS_REVIEW' && <ScoreBandBadge score={row.top_score} status={row.status} />}
            </span>
            <span className="hidden text-right text-[13px] whitespace-nowrap text-muted md:block">{formatRelative(row.updated_at)}</span>
          </li>
        ))}
      </ul>
      {data && rows.length === 0 && (
        <EmptyState icon={<FileSearch className="size-5" />} title={emptyTitle ?? 'No documents match these filters'} description="Adjust the filters or search." />
      )}
      {data && selected.size === 0 && data.total > 0 && (
        <p className="sr-only">{formatNumber(data.total)} documents</p>
      )}
    </div>
  )
}
