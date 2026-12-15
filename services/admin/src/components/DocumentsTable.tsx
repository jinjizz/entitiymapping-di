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
    <div className="flex animate-fade-in items-center gap-3 border-b border-primary/20 bg-primary-soft px-4 py-2.5 text-sm">
      <span className="font-medium text-primary-dark tabular">{ids.length} selected</span>
      <span className="text-primary-dark/70">Approve maps each document to its top candidate.</span>
      <div className="ml-auto flex gap-2">
        <Button size="sm" variant="success" icon={<Check className="size-3.5" />} loading={bulk.isPending} onClick={() => run('APPROVE')}>
          Approve top match
        </Button>
        <Button size="sm" variant="danger" icon={<Trash2 className="size-3.5" />} disabled={bulk.isPending} onClick={() => run('DISCARD')}>
          Discard
        </Button>
      </div>
    </div>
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
    <div className="overflow-hidden rounded-xl bg-surface shadow-card">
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
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-line bg-canvas/60 text-left text-xs text-muted">
            <tr>
              <th className="w-10 px-4 py-2.5">
                <Checkbox
                  label="Select all on this page"
                  checked={rows.length > 0 && selectedOnPage.length === rows.length}
                  indeterminate={selectedOnPage.length > 0 && selectedOnPage.length < rows.length}
                  onChange={(on) => setSelected(on ? new Set([...selected, ...pageIds]) : new Set([...selected].filter((id) => !pageIds.includes(id))))}
                />
              </th>
              <th className="px-3 py-2.5 font-medium">Document</th>
              <th className="px-3 py-2.5 font-medium">Type</th>
              <th className="px-3 py-2.5 font-medium">Status</th>
              <th className="px-3 py-2.5 font-medium">Top match</th>
              <th className="px-3 py-2.5 font-medium">Match</th>
              <th className="px-3 py-2.5 text-right font-medium">Updated</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {loading && !data
              ? Array.from({ length: 8 }, (_, i) => (
                  <tr key={i}>
                    <td colSpan={7} className="px-4 py-3">
                      <Skeleton className="h-5 w-full" />
                    </td>
                  </tr>
                ))
              : rows.map((row) => (
                  <tr
                    key={row.id}
                    onClick={() => onOpen(row.id)}
                    className={cx('cursor-pointer transition-colors', row.id === selectedId ? 'bg-primary-soft/60' : selected.has(row.id) ? 'bg-primary-soft/30' : 'hover:bg-hover')}
                  >
                    <td className="px-4 py-3">
                      <Checkbox label={`Select ${row.file_name}`} checked={selected.has(row.id)} onChange={(on) => toggle(row.id, on)} />
                    </td>
                    <td className="max-w-md px-3 py-3">
                      <p className="truncate font-medium text-ink" title={row.file_name}>{row.file_name}</p>
                      <p className="truncate text-xs text-muted" title={`${row.source_name} / ${row.folder}`}>
                        <SourceLogo name={row.source_name} className="mr-1 inline size-3.5 align-[-3px]" />{row.source_name} / {row.folder || '(root)'}
                      </p>
                    </td>
                    <td className="px-3 py-3 whitespace-nowrap text-ink-2">
                      <span className="flex items-center gap-1.5">
                        <DocTypeIcon docType={row.doc_type} className="size-3.5 text-subtle" />
                        {docTypeLabel(row.doc_type)}
                      </span>
                    </td>
                    <td className="px-3 py-3">
                      <StatusBadge status={row.status} />
                      {row.error_code && <p className="mt-1 font-mono text-[10.5px] text-bad">{row.error_code}</p>}
                    </td>
                    <td className="px-3 py-3">
                      <p className="font-mono text-xs text-ink">{row.top_property_code ?? '—'}</p>
                      {row.top_reason && <p className="max-w-56 truncate text-[11px] text-muted" title={row.top_reason}>{row.top_reason}</p>}
                    </td>
                    <td className="px-3 py-3"><ScoreBandBadge score={row.top_score} status={row.status} /></td>
                    <td className="px-3 py-3 text-right text-xs whitespace-nowrap text-muted">{formatRelative(row.updated_at)}</td>
                  </tr>
                ))}
          </tbody>
        </table>
      </div>
      {data && rows.length === 0 && (
        <EmptyState icon={<FileSearch className="size-5" />} title={emptyTitle ?? 'No documents match these filters'} description="Adjust the filters or search." />
      )}
      {data && selected.size === 0 && data.total > 0 && (
        <p className="sr-only">{formatNumber(data.total)} documents</p>
      )}
    </div>
  )
}
