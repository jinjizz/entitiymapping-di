import { ArrowLeft, ChevronLeft, ChevronRight, CircleCheck, ExternalLink } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'

import type { DocStatus } from '@propdocs/shared/api/types'
import { cx, formatNumber } from '@propdocs/shared/lib/format'
import { Button, IconButton } from '@propdocs/shared/ui/Button'
import { EmptyState, Kbd, Skeleton, Spinner } from '@propdocs/shared/ui/Feedback'
import { SearchInput } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { adminFileUrl, useAssign, useDocument, useDocuments } from '../../api/hooks'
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
  const [reading, setReading] = useState(false) // on a phone: the list, or one document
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
    if (!next) setReading(false)
  }, [rows, index])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (isTyping(event.target) || event.metaKey || event.ctrlKey || event.altKey) return
      if (event.key === 'j' || event.key === 'ArrowDown') { event.preventDefault(); move(1) }
      if (event.key === 'k' || event.key === 'ArrowUp') { event.preventDefault(); move(-1) }
      if (event.key === 'a' && (detail.data?.candidates[0]?.score ?? 0) >= 0.5 && detail.data && detail.data.document.status !== 'ERROR') {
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
      <div className={cx('w-full shrink-0 flex-col border-r border-line bg-surface lg:flex lg:w-80', reading ? 'hidden' : 'flex')}>
        <div className="space-y-2 border-b border-line p-3">
          <SearchInput value={q} onChange={onQ} placeholder="File name, address or code" aria-label="Filter queue" />
          <div className="flex items-center justify-between text-xs text-muted">
            <span className="tabular">{formatNumber(total)} waiting</span>
            <span className="hidden items-center gap-1 lg:flex"><Kbd>J</Kbd><Kbd>K</Kbd> move · <Kbd>A</Kbd> approve</span>
          </div>
        </div>
        <ul className="min-h-0 flex-1 overflow-y-auto" aria-label="Review queue">
          {list.isLoading && Array.from({ length: 8 }, (_, i) => <li key={i} className="p-3"><Skeleton className="h-10" /></li>)}
          {rows.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                onClick={() => { setSelectedId(row.id); setReading(true) }}
                className={cx('w-full cursor-pointer border-b border-l-2 border-b-line px-4 py-3 text-left transition-colors',
                  row.id === selectedId ? 'border-l-transparent lg:border-l-primary lg:bg-primary-soft/70' : 'border-l-transparent hover:bg-hover')}
              >
                <p className="truncate text-sm font-medium text-ink" title={row.file_name}>{row.file_name}</p>
                <p className="mt-0.5 truncate text-[13px] text-muted">{row.filed_under[0] ? `Filed under ${row.filed_under[0].address}` : row.top_property_address ? `Maybe ${row.top_property_address}` : 'No suggestion'}</p>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <span className="flex min-w-0 items-center gap-1.5 text-xs text-muted"><SourceLogo name={row.source_name} className="size-4" /><span className="truncate">{row.folder || row.source_name}</span></span>
                  <ScoreBandBadge score={row.top_score} status={row.status} />
                </div>
              </button>
            </li>
          ))}
        </ul>
        {list.data && rows.length === 0 && (
          <EmptyState className="lg:hidden" icon={<CircleCheck className="size-5 text-ok" />} title="Nothing is waiting for you" description="When PropDocs is not sure about a document, it appears here." />
        )}
        {pages > 1 && (
          <div className="flex items-center justify-between border-t border-line px-3 py-2 text-xs text-muted">
            <IconButton label="Previous page" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft className="size-4" /></IconButton>
            Page {page} of {pages}
            <IconButton label="Next page" disabled={page >= pages} onClick={() => setPage(page + 1)}><ChevronRight className="size-4" /></IconButton>
          </div>
        )}
      </div>

      {list.data && rows.length === 0 ? (
        <div className="hidden flex-1 items-center justify-center lg:flex">
          <EmptyState icon={<CircleCheck className="size-5 text-ok" />} title="Nothing is waiting for you" description="When PropDocs is not sure about a document, it appears here." />
        </div>
      ) : !detail.data ? (
        <div className="hidden flex-1 items-center justify-center lg:flex"><Spinner /></div>
      ) : (
        <>
          <div className="hidden min-w-0 flex-1 lg:block"><PdfViewer detail={detail.data} /></div>
          <div className={cx('w-full shrink-0 flex-col border-l border-line bg-surface lg:flex lg:w-[400px]', reading ? 'flex' : 'hidden')}>
            {/* Phones cannot show a PDF inside a page, so it opens on its own. */}
            <div className="flex items-center justify-between gap-2 border-b border-line px-3 py-2 lg:hidden">
              <Button variant="ghost" icon={<ArrowLeft className="size-4" />} onClick={() => setReading(false)}>All {formatNumber(total)}</Button>
              <a href={adminFileUrl(detail.data.document.id)} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-1.5 rounded-full px-3.5 text-sm font-medium text-ink shadow-bevel">Open the PDF <ExternalLink className="size-4" aria-hidden /></a>
            </div>
            <div className="min-h-0 flex-1"><DecisionPanel key={detail.data.document.id} detail={detail.data} onDecided={advance} /></div>
          </div>
        </>
      )}
    </div>
  )
}
