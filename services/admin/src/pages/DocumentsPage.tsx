import { SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { DOC_STATUSES } from '@propdocs/shared/api/types'
import type { DocStatus } from '@propdocs/shared/api/types'
import { STATUS_LABEL, STATUS_TONE } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { docTypeLabel } from '@propdocs/shared/ui/DocType'
import { ErrorState } from '@propdocs/shared/ui/Feedback'
import { FilterChips, SearchInput, Select } from '@propdocs/shared/ui/Form'

import { useDocuments, useMetrics, useSources } from '../api/hooks'
import { DocumentDrawer } from '../components/DocumentDrawer'
import { DocumentsTable } from '../components/DocumentsTable'
import { PageHeader } from '../layout/PageHeader'

const CONFIDENCE: Record<string, { label: string; min?: number; max?: number }> = {
  any: { label: 'Any confidence' },
  auto: { label: 'Strong match', min: 0.85 },
  review: { label: 'Needs a look', min: 0.5, max: 0.8499 },
  low: { label: 'Weak match', max: 0.4999 },
}
const DOT: Record<string, string> = { ok: 'bg-ok', warn: 'bg-warn', bad: 'bg-bad', info: 'bg-primary', neutral: 'bg-subtle', brand: 'bg-copper' }

/** Every document in one list. The status filter and the open document live in the address (?status=, ?doc=), so
 * Home and a property can link straight to what they mean. */
export function DocumentsPage() {
  const [params, setParams] = useSearchParams()
  const statuses = params.getAll('status').filter((s): s is DocStatus => (DOC_STATUSES as readonly string[]).includes(s))
  const openId = params.get('doc') ? Number(params.get('doc')) : null
  const [docType, setDocType] = useState('')
  const [sourceId, setSourceId] = useState('')
  const [confidence, setConfidence] = useState('any')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const narrowed = [docType, sourceId, confidence !== 'any'].filter(Boolean).length
  const [more, setMore] = useState(false)
  const metrics = useMetrics()
  const sources = useSources()
  const range = CONFIDENCE[confidence]
  const query = useDocuments({
    status: statuses, doc_type: docType ? [docType] : [], source_id: sourceId ? Number(sourceId) : undefined, q,
    min_score: range.min, max_score: range.max, page, page_size: pageSize,
  })

  const change = (edit: (next: URLSearchParams) => void) => setParams((p) => { const next = new URLSearchParams(p); edit(next); return next }, { replace: true })
  const setOpenId = (id: number | null) => change((p) => (id === null ? p.delete('doc') : p.set('doc', String(id))))
  const setStatuses = (next: DocStatus[]) => { setPage(1); change((p) => { p.delete('status'); next.forEach((s) => p.append('status', s)) }) }
  const reset = <T,>(setter: (value: T) => void) => (value: T) => { setter(value); setPage(1) }

  return (
    <>
      <PageHeader title="Documents" description="Every file found in your sources, and the property it belongs to." />
      <div className="mb-4 space-y-3">
        <div className="flex gap-2">
          <SearchInput value={q} onChange={reset(setQ)} placeholder="File name, address or property code" aria-label="Search documents" className="flex-1" />
          <Button icon={<SlidersHorizontal className="size-4" />} aria-expanded={more} onClick={() => setMore((v) => !v)}>
            Filters{narrowed > 0 && ` (${narrowed})`}
          </Button>
        </div>
        {more && (
          <div className="grid gap-2 sm:grid-cols-3">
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
            <Select value={confidence} onChange={(e) => reset(setConfidence)(e.target.value)} aria-label="Match confidence">
              {Object.entries(CONFIDENCE).map(([key, c]) => <option key={key} value={key}>{c.label}</option>)}
            </Select>
          </div>
        )}
        <FilterChips<DocStatus>
          label="Status"
          active={statuses}
          onToggle={(s) => setStatuses(statuses.includes(s) ? statuses.filter((x) => x !== s) : [...statuses, s])}
          onClear={() => setStatuses([])}
          options={DOC_STATUSES.map((s) => ({ value: s, label: STATUS_LABEL[s], dot: DOT[STATUS_TONE[s]], count: metrics.data?.by_status[s] ?? 0 }))}
        />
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
