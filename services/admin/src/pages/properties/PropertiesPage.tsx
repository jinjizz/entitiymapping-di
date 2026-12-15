import { ChevronRight, Plus } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { formatNumber } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SearchInput, SegmentedControl } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'

import { useCoverage, useMetrics } from '../../api/hooks'
import { PropertyHoverCard, PropertyThumb } from '../../components/PropertyHoverCard'
import { PageHeader } from '../../layout/AppShell'
import { PropertyDrawer } from './PropertyDrawer'

/** Every building in one list; click a row to see its documents, attach one, or edit it. The open property
 * lives in the address (?property=12, ?property=new) so a link or the back button lands on it. */
export function PropertiesPage() {
  const [q, setQ] = useState('')
  const [scope, setScope] = useState<'all' | 'gaps'>('all')
  const [page, setPage] = useState(1)
  const [params, setParams] = useSearchParams()
  const coverage = useCoverage(page, q, scope === 'gaps')
  const metrics = useMetrics()

  const open = params.get('property')
  const openId = open && open !== 'new' ? Number(open) : null
  const show = (value: string | null) => setParams(value ? { property: value } : {}, { replace: !value })

  return (
    <>
      <PageHeader
        title="Properties"
        description="Every building, what visitors see, and the documents attached to it."
        actions={<Button variant="primary" icon={<Plus className="size-4" />} onClick={() => show('new')}>Add property</Button>}
      />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <SearchInput value={q} onChange={(v) => { setQ(v); setPage(1) }} placeholder="Address, city or code" className="w-80" aria-label="Search properties" />
        <SegmentedControl
          value={scope}
          onChange={(v) => { setScope(v); setPage(1) }}
          options={[
            { value: 'all', label: 'All', count: metrics.data?.listed_properties },
            { value: 'gaps', label: 'No public documents', count: metrics.data?.listing_gaps },
          ]}
        />
      </div>
      {coverage.isError ? (
        <ErrorState error={coverage.error} onRetry={() => coverage.refetch()} />
      ) : (
        <Card className="overflow-hidden">
          {/* Page controls sit above the list, beside its filters. */}
          {coverage.data && coverage.data.total > 0 && (
            <Pagination className="border-b border-line px-5 py-3" page={coverage.data.page} pageSize={coverage.data.page_size} total={coverage.data.total} onPage={setPage} />
          )}
          <ul className="divide-y divide-line">
            {!coverage.data && Array.from({ length: 8 }, (_, i) => <li key={i} className="px-5 py-4"><Skeleton className="h-5" /></li>)}
            {coverage.data?.items.map(({ property: p, published_documents, accepted_documents, pending_review }) => (
              <li key={p.id}>
                <button type="button" onClick={() => show(String(p.id))} className="flex w-full items-center gap-4 px-5 py-3 text-left hover:bg-hover">
                  <PropertyHoverCard id={p.id} withLink={false}><PropertyThumb id={p.id} className="size-11" /></PropertyHoverCard>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium text-ink">{p.street_number} {p.street_name}</span>
                    <span className="block truncate text-xs text-muted">{p.city} · {formatNumber(p.building_sqft)} sq ft · <span className="font-mono">{p.property_code}</span></span>
                  </span>
                  <span className="hidden w-40 text-right text-xs text-muted sm:block">
                    {accepted_documents} document{accepted_documents === 1 ? '' : 's'}
                    {pending_review > 0 && <span className="text-warn"> · {pending_review} waiting</span>}
                  </span>
                  <span className="w-32 text-right">
                    {p.is_listed === false ? <Badge tone="warn">Hidden</Badge>
                      : published_documents > 0 ? <Badge tone="ok">{published_documents} public</Badge> : <Badge>No public docs</Badge>}
                  </span>
                  <ChevronRight className="size-4 text-subtle" aria-hidden />
                </button>
              </li>
            ))}
          </ul>
          {coverage.data?.items.length === 0 && <EmptyState title="No properties match" description="Try another address or add the property." />}
        </Card>
      )}
      {open && <PropertyDrawer id={openId} onClose={() => show(null)} onCreated={(id) => show(String(id))} />}
    </>
  )
}
