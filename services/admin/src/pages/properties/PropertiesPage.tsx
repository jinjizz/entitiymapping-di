import { ChevronRight, Plus, SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import type { PropertyFilters, PropertySort, PropertyState } from '@propdocs/shared/api/types'
import { cx, formatKnown, formatYear } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { FilterChips, SearchInput, Select } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'

import { useCoverage, useMetrics } from '../../api/hooks'
import { PropertyHoverCard, PropertyThumb } from '../../components/PropertyHoverCard'
import { PageHeader } from '../../layout/PageHeader'
import { PropertyDrawer } from './PropertyDrawer'

// The chips answer the questions people ask of the list; their counts come from the server, after the other filters.
const STATES: { value: PropertyState; label: string; dot: string }[] = [
  { value: 'all', label: 'All', dot: 'bg-subtle' },
  { value: 'gaps', label: 'No public documents', dot: 'bg-warn' },
  { value: 'waiting', label: 'Documents waiting', dot: 'bg-primary' },
  { value: 'complete', label: 'Complete', dot: 'bg-ok' },
  { value: 'hidden', label: 'Hidden', dot: 'bg-bad' },
]

const SORTS: Record<PropertySort, string> = {
  attention: 'Needs attention first',
  address: 'Street, A to Z',
  city: 'City',
  documents: 'Most documents',
  size: 'Largest building',
  newest: 'Newest building',
}

const COLUMNS = 'md:grid-cols-[2.75rem_minmax(0,1fr)_9.5rem_6rem_10rem_1rem]'

/** Every building in one list, filtered like the documents list; click a row to see its documents, attach one, or
 * edit it. The open property lives in the address (?property=12, ?property=new) so a link lands on it. */
export function PropertiesPage() {
  const [filters, setFilters] = useState<PropertyFilters>({ state: 'all', sort: 'attention' })
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const [params, setParams] = useSearchParams()
  const coverage = useCoverage(page, pageSize, filters)
  const metrics = useMetrics()
  const facets = coverage.data?.facets

  const set = (patch: Partial<PropertyFilters>) => { setFilters((f) => ({ ...f, ...patch })); setPage(1) }
  const [more, setMore] = useState(false)
  const extra = [filters.city, filters.doc_type].filter(Boolean).length
  const narrowed = Boolean(filters.q || filters.city || filters.doc_type || filters.state !== 'all')
  const open = params.get('property')
  const openId = open && open !== 'new' ? Number(open) : null
  const show = (value: string | null) => setParams(value ? { property: value } : {}, { replace: !value })

  return (
    <>
      <PageHeader
        title="Properties"
        description="Every building, its documents, and what visitors see."
        actions={<Button variant="primary" icon={<Plus className="size-4" />} onClick={() => show('new')}>Add property</Button>}
      />
      <div className="mb-4 space-y-3">
        <div className="flex gap-2">
          <SearchInput value={filters.q ?? ''} onChange={(q) => set({ q })} placeholder="Address, city, postcode or code" aria-label="Search properties" className="flex-1" />
          <Button icon={<SlidersHorizontal className="size-4" />} aria-expanded={more} onClick={() => setMore((v) => !v)}>
            Filters{extra > 0 && ` (${extra})`}
          </Button>
        </div>
        {more && (
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <Select value={filters.city ?? ''} onChange={(e) => set({ city: e.target.value })} aria-label="City">
              <option value="">All cities</option>
              {facets?.cities.map((c) => <option key={c.city} value={c.city}>{c.city} ({c.count})</option>)}
            </Select>
            <Select value={filters.doc_type ?? ''} onChange={(e) => set({ doc_type: e.target.value, missing_type: e.target.value ? filters.missing_type : false })} aria-label="Document type">
              <option value="">Any document type</option>
              {Object.keys(metrics.data?.by_doc_type ?? {}).filter((t) => t !== 'UNKNOWN').sort().map((t) => (
                <option key={t} value={t}>{docTypeLabel(t)}</option>
              ))}
            </Select>
            <Select
              value={filters.missing_type ? 'missing' : 'has'}
              onChange={(e) => set({ missing_type: e.target.value === 'missing' })}
              disabled={!filters.doc_type}
              aria-label="Has or is missing that document type"
            >
              <option value="has">has it</option>
              <option value="missing">is missing it</option>
            </Select>
            <Select value={filters.sort} onChange={(e) => set({ sort: e.target.value as PropertySort })} aria-label="Sort">
              {Object.entries(SORTS).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
            </Select>
          </div>
        )}
        <FilterChips<PropertyState>
          label="State"
          active={[filters.state ?? 'all']}
          onToggle={(state) => set({ state })}
          options={STATES.map((s) => ({ value: s.value, label: s.label, dot: s.dot, count: facets?.states[s.value] }))}
        />
      </div>
      {coverage.isError ? (
        <ErrorState error={coverage.error} onRetry={() => coverage.refetch()} />
      ) : (
        <Card className="overflow-hidden">
          {/* Page controls sit above the list, beside its filters. */}
          {coverage.data && coverage.data.total > 0 && (
            <Pagination
              className="border-b border-line px-5 py-3"
              page={coverage.data.page} pageSize={coverage.data.page_size} total={coverage.data.total}
              onPage={setPage} pageSizes={[25, 50, 100]} onPageSize={(n) => { setPageSize(n); setPage(1) }}
            />
          )}
          <div className={cx('hidden gap-4 border-b border-line px-5 py-2 text-xs font-medium text-muted md:grid', COLUMNS)}>
            <span /><span>Building</span><span>Types on file</span><span className="text-right">Documents</span><span className="text-right">Website</span><span />
          </div>
          <ul className="divide-y divide-line">
            {!coverage.data && Array.from({ length: 8 }, (_, i) => <li key={i} className="px-5 py-4"><Skeleton className="h-5" /></li>)}
            {coverage.data?.items.map(({ property: p, published_documents, accepted_documents, pending_review, doc_types }) => (
              <li key={p.id}>
                <button
                  type="button"
                  onClick={() => show(String(p.id))}
                  className={cx('grid w-full grid-cols-[2.75rem_minmax(0,1fr)_1rem] items-center cursor-pointer gap-3 px-4 py-3 text-left hover:bg-hover sm:gap-4 sm:px-5', COLUMNS)}
                >
                  <PropertyHoverCard id={p.id} withLink={false}><PropertyThumb id={p.id} className="size-11" /></PropertyHoverCard>
                  <span className="min-w-0">
                    <span className="block truncate font-medium text-ink">{p.street_number} {p.street_name}</span>
                    <span className="block truncate text-xs text-muted">
                      {p.city} {p.zipcode} <span className="md:hidden">· {published_documents > 0 ? `${published_documents} on the website` : pending_review > 0 ? `${pending_review} waiting` : 'no public documents'}</span><span className="hidden md:inline">· {formatKnown(p.building_sqft, ' sq ft')} · built {formatYear(p.year_built)} · <span className="font-mono">{p.property_code}</span></span>
                    </span>
                  </span>
                  <span className="hidden items-center gap-1 md:flex">
                    {doc_types.length === 0 && <span className="text-xs text-subtle">None yet</span>}
                    {doc_types.slice(0, 5).map((t) => (
                      <span key={t} title={docTypeLabel(t)} className="grid size-6 place-items-center rounded-md bg-sidebar text-ink-2">
                        <DocTypeIcon docType={t} className="size-3.5" />
                        <span className="sr-only">{docTypeLabel(t)}</span>
                      </span>
                    ))}
                    {doc_types.length > 5 && <span className="text-xs text-muted">+{doc_types.length - 5}</span>}
                  </span>
                  <span className="hidden text-right text-[13px] tabular md:block">
                    <span className="text-ink-2">{accepted_documents} filed</span>
                    {pending_review > 0 && <span className="block text-warn">{pending_review} waiting</span>}
                  </span>
                  <span className="hidden text-right md:block">
                    {p.is_listed === false ? <Badge tone="bad">Hidden</Badge>
                      : published_documents > 0 ? <Badge tone="ok">{published_documents} on the website</Badge> : <Badge>No public documents</Badge>}
                  </span>
                  <ChevronRight className="size-4 text-subtle" aria-hidden />
                </button>
              </li>
            ))}
          </ul>
          {coverage.data?.items.length === 0 && (
            <EmptyState title="No buildings match" description={narrowed ? 'Clear a filter or try another address.' : 'Add the first property.'} />
          )}
        </Card>
      )}
      {open && <PropertyDrawer id={openId} onClose={() => show(null)} onCreated={(id) => show(String(id))} />}
    </>
  )
}
