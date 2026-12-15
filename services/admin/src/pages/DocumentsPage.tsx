import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { DOC_STATUSES } from '@propdocs/shared/api/types'
import type { DocStatus } from '@propdocs/shared/api/types'
import { cx, titleCase } from '@propdocs/shared/lib/format'
import { STATUS_TONE } from '@propdocs/shared/ui/Badge'
import { docTypeLabel } from '@propdocs/shared/ui/DocType'
import { ErrorState } from '@propdocs/shared/ui/Feedback'
import { SearchInput, Select } from '@propdocs/shared/ui/Form'

import { useDocuments, useMetrics, useSources } from '../api/hooks'
import { DocumentDrawer } from '../components/DocumentDrawer'
import { DocumentsTable } from '../components/DocumentsTable'
import { PageHeader } from '../layout/AppShell'

const SCORE_BANDS: Record<string, { label: string; min?: number; max?: number }> = {
  any: { label: 'Any score' },
  auto: { label: 'Auto band (≥ 0.85)', min: 0.85 },
  review: { label: 'Review band (0.50 – 0.85)', min: 0.5, max: 0.8499 },
  low: { label: 'Below 0.50', max: 0.4999 },
}

const DOT: Record<string, string> = { ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', info: 'bg-primary', neutral: 'bg-subtle', brand: 'bg-copper' }

export function DocumentsPage() {
  const [statuses, setStatuses] = useState<DocStatus[]>([])
  const [docType, setDocType] = useState('')
  const [sourceId, setSourceId] = useState('')
  const [band, setBand] = useState('any')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(50)
  // The open document lives in the address (?doc=12) so a property can link straight to it.
  const [params, setParams] = useSearchParams()
  const openId = params.get('doc') ? Number(params.get('doc')) : null
  const setOpenId = (id: number | null) => setParams((p) => { const next = new URLSearchParams(p); if (id === null) next.delete('doc'); else next.set('doc', String(id)); return next })
  const metrics = useMetrics()
  const sources = useSources()
  const score = SCORE_BANDS[band]
  const query = useDocuments({
    status: statuses, doc_type: docType ? [docType] : [], source_id: sourceId ? Number(sourceId) : undefined, q,
    min_score: score.min, max_score: score.max, page, page_size: pageSize,
  })
  const reset = <T,>(setter: (value: T) => void) => (value: T) => { setter(value); setPage(1) }
  const toggleStatus = (status: DocStatus) =>
    reset(setStatuses)(statuses.includes(status) ? statuses.filter((s) => s !== status) : [...statuses, status])

  return (
    <>
      <PageHeader
        title="Documents"
        description="Every file discovered across connected sources, with its extraction result, routing decision and current mapping."
      />
      <div className="mb-4 space-y-3">
        <div className="flex flex-wrap gap-1.5">
          {DOC_STATUSES.map((status) => {
            const active = statuses.includes(status)
            return (
              <button
                key={status}
                type="button"
                onClick={() => toggleStatus(status)}
                aria-pressed={active}
                className={cx(
                  'inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ring-1 ring-inset transition-colors',
                  active ? 'bg-ink text-white ring-ink' : 'bg-surface text-ink-2 ring-line-strong hover:bg-hover',
                )}
              >
                <span className={cx('size-1.5 rounded-full', DOT[STATUS_TONE[status]])} aria-hidden />
                {titleCase(status)}
                <span className={cx('tabular', active ? 'text-white/70' : 'text-muted')}>{metrics.data?.by_status[status] ?? 0}</span>
              </button>
            )
          })}
          {statuses.length > 0 && (
            <button type="button" onClick={() => reset(setStatuses)([])} className="px-2 text-xs font-medium text-primary hover:underline">
              Clear
            </button>
          )}
        </div>
        <div className="grid gap-2 md:grid-cols-[minmax(0,2fr)_1fr_1fr_1fr]">
          <SearchInput value={q} onChange={reset(setQ)} placeholder="Search file name, folder or property code" aria-label="Search documents" />
          <Select value={docType} onChange={(e) => reset(setDocType)(e.target.value)} aria-label="Document type">
            <option value="">All types</option>
            {Object.keys(metrics.data?.by_doc_type ?? {}).sort().map((t) => (
              <option key={t} value={t}>{docTypeLabel(t)} ({metrics.data?.by_doc_type[t]})</option>
            ))}
          </Select>
          <Select value={sourceId} onChange={(e) => reset(setSourceId)(e.target.value)} aria-label="Source">
            <option value="">All sources</option>
            {sources.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
          <Select value={band} onChange={(e) => reset(setBand)(e.target.value)} aria-label="Score band">
            {Object.entries(SCORE_BANDS).map(([key, b]) => <option key={key} value={key}>{b.label}</option>)}
          </Select>
        </div>
      </div>
      {query.isError ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : (
        <DocumentsTable
          data={query.data}
          loading={query.isLoading}
          selectedId={openId}
          onOpen={setOpenId}
          onPage={setPage}
          onPageSize={(size) => { setPageSize(size); setPage(1) }}
        />
      )}
      {openId !== null && <DocumentDrawer id={openId} onClose={() => setOpenId(null)} />}
    </>
  )
}
