import { ChevronLeft, ChevronRight, PartyPopper } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'

import type { DocStatus } from '@propdocs/shared/api/types'
import { cx, formatNumber } from '@propdocs/shared/lib/format'
import { IconButton } from '@propdocs/shared/ui/Button'
import { EmptyState, Kbd, Skeleton, Spinner } from '@propdocs/shared/ui/Feedback'
import { SearchInput } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAssign, useDocument, useDocuments } from '../../api/hooks'
import { DecisionPanel } from '../../components/DecisionPanel'
import { PdfViewer } from '../../components/PdfViewer'
import { ScoreBandBadge } from '../../components/Evidence'
import { SourceLogo } from '../../components/SourceLogo'

const FOCUS_PAGE_SIZE = 50

function isTyping(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))
}

export function FocusQueue({ statuses, spotCheck = false, q, onQ }: { statuses: DocStatus[]; spotCheck?: boolean; q: string; onQ: (q: string) => void }) {
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const list = useDocuments({ status: statuses, doc_type: [], spot_check: spotCheck || undefined, q, page, page_size: FOCUS_PAGE_SIZE })
  const rows = useMemo(() => list.data?.items ?? [], [list.data])
  const detail = useDocument(selectedId)
  const assign = useAssign()
  const toast = useToast()

  useEffect(() => {
    setPage(1)
  }, [q, statuses])
  useEffect(() => {
    if (rows.length && (selectedId === null || !rows.some((r) => r.id === selectedId))) setSelectedId(rows[0].id)
    if (!rows.length) setSelectedId(null)
  }, [rows, selectedId])

  const index = rows.findIndex((r) => r.id === selectedId)
  const move = useCallback(
    (delta: number) => {
      const next = rows[Math.min(rows.length - 1, Math.max(0, index + delta))]
      if (next) setSelectedId(next.id)
    },
    [rows, index],
  )
  const advance = useCallback(() => {
    const next = rows[index + 1] ?? rows[index - 1]
    setSelectedId(next ? next.id : null)
  }, [rows, index])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (isTyping(event.target) || event.metaKey || event.ctrlKey || event.altKey) return
      if (event.key === 'j' || event.key === 'ArrowDown') { event.preventDefault(); move(1) }
      if (event.key === 'k' || event.key === 'ArrowUp') { event.preventDefault(); move(-1) }
      if (event.key === 'a' && detail.data?.candidates[0] && detail.data.document.status !== 'ERROR') {
        const top = detail.data.candidates[0]
        assign.mutate({ id: detail.data.document.id, propertyId: top.property_id }, {
          onSuccess: () => { toast.push('ok', 'Match approved', top.address ?? undefined); advance() },
          onError: (error) => toast.push('bad', 'Decision rejected', error.message),
        })
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [move, advance, detail.data, assign, toast])

  const total = list.data?.total ?? 0
  const pages = Math.max(1, Math.ceil(total / FOCUS_PAGE_SIZE))
  return (
    <div className="flex h-full min-h-0">
      <div className="flex w-80 shrink-0 flex-col border-r border-line bg-surface">
        <div className="space-y-2 border-b border-line p-3">
          <SearchInput value={q} onChange={onQ} placeholder="Filter by file, folder or code" aria-label="Filter queue" />
          <div className="flex items-center justify-between text-xs text-muted">
            <span className="tabular">{formatNumber(total)} waiting</span>
            <span className="flex items-center gap-1"><Kbd>J</Kbd><Kbd>K</Kbd> move · <Kbd>A</Kbd> approve</span>
          </div>
        </div>
        <ul className="min-h-0 flex-1 overflow-y-auto" aria-label="Review queue">
          {list.isLoading && Array.from({ length: 8 }, (_, i) => <li key={i} className="p-3"><Skeleton className="h-10" /></li>)}
          {rows.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                onClick={() => setSelectedId(row.id)}
                className={cx('w-full border-l-2 px-3 py-2.5 text-left transition-colors',
                  row.id === selectedId ? 'border-primary bg-primary-soft/70' : 'border-transparent hover:bg-hover')}
              >
                <p className="truncate text-sm font-medium text-ink" title={row.file_name}>{row.file_name}</p>
                <p className="truncate text-[11px] text-muted"><SourceLogo name={row.source_name} className="mr-1 inline size-3 align-[-2px]" />{row.source_name} / {row.folder || '(root)'}</p>
                <div className="mt-1.5 flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-ink-2">{row.top_property_code ?? 'no candidate'}</span>
                  <ScoreBandBadge score={row.top_score} status={row.status} />
                </div>
                {row.status === 'CONFLICT' && <p className="mt-1 text-[11px] font-medium text-bad">Conflict: competing document</p>}
              </button>
            </li>
          ))}
        </ul>
        {pages > 1 && (
          <div className="flex items-center justify-between border-t border-line px-3 py-2 text-xs text-muted">
            <IconButton label="Previous page" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft className="size-4" /></IconButton>
            Page {page} of {pages}
            <IconButton label="Next page" disabled={page >= pages} onClick={() => setPage(page + 1)}><ChevronRight className="size-4" /></IconButton>
          </div>
        )}
      </div>

      {list.data && rows.length === 0 ? (
        <div className="flex flex-1 items-center justify-center">
          <EmptyState icon={<PartyPopper className="size-5" />} title="Queue is clear" description="Nothing is waiting for a decision. New uncertain matches appear here after the next sync." />
        </div>
      ) : !detail.data ? (
        <div className="flex flex-1 items-center justify-center"><Spinner /></div>
      ) : (
        <>
          <div className="min-w-0 flex-1"><PdfViewer detail={detail.data} /></div>
          <div className="w-[400px] shrink-0 border-l border-line bg-surface">
            <DecisionPanel key={detail.data.document.id} detail={detail.data} onDecided={advance} />
          </div>
        </>
      )}
    </div>
  )
}
