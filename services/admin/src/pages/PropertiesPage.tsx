import { ExternalLink } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { formatNumber } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SearchInput, SegmentedControl } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'

import { useCoverage, useMetrics } from '../api/hooks'
import { PageHeader } from '../layout/AppShell'

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'

export function PropertiesPage() {
  const [q, setQ] = useState('')
  const [scope, setScope] = useState<'all' | 'gaps'>('all')
  const [page, setPage] = useState(1)
  const coverage = useCoverage(page, q, scope === 'gaps')
  const metrics = useMetrics()

  return (
    <>
      <PageHeader
        title="Properties"
        description="Document coverage per property in the master list. Properties with items waiting in review are listed first."
      />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <SearchInput value={q} onChange={(v) => { setQ(v); setPage(1) }} placeholder="Code, parcel, street or city" className="w-80" aria-label="Search properties" />
        <SegmentedControl
          value={scope}
          onChange={(v) => { setScope(v); setPage(1) }}
          options={[
            { value: 'all', label: 'All', count: metrics.data?.listed_properties },
            { value: 'gaps', label: 'Listing gaps', count: metrics.data?.listing_gaps },
          ]}
        />
      </div>
      {coverage.isError ? (
        <ErrorState error={coverage.error} onRetry={() => coverage.refetch()} />
      ) : (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead className="border-b border-line bg-canvas/60 text-left text-xs text-muted">
              <tr>
                <th className="px-5 py-2.5 font-medium">Property</th>
                <th className="px-3 py-2.5 font-medium">Code / parcel</th>
                <th className="px-3 py-2.5 text-right font-medium">Building SF</th>
                <th className="px-3 py-2.5 text-right font-medium">Public docs</th>
                <th className="px-3 py-2.5 text-right font-medium">All accepted</th>
                <th className="px-3 py-2.5 text-right font-medium">In review</th>
                <th className="px-5 py-2.5" />
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {!coverage.data && Array.from({ length: 8 }, (_, i) => (
                <tr key={i}><td colSpan={7} className="px-5 py-3"><Skeleton className="h-5" /></td></tr>
              ))}
              {coverage.data?.items.map(({ property: p, published_documents, accepted_documents, pending_review }) => (
                <tr key={p.id} className="hover:bg-hover">
                  <td className="px-5 py-3">
                    <p className="font-medium text-ink">{p.street_number} {p.street_name}</p>
                    <p className="text-xs text-muted">{p.city}, WA {p.zipcode}</p>
                  </td>
                  <td className="px-3 py-3 font-mono text-xs text-ink-2">
                    {p.property_code}<br /><span className="text-muted">{p.pin}</span>
                  </td>
                  <td className="px-3 py-3 text-right tabular">{formatNumber(p.building_sqft)}</td>
                  <td className="px-3 py-3 text-right">
                    {published_documents > 0 ? <Badge tone="ok">{published_documents}</Badge> : <Badge tone="warn">Gap</Badge>}
                  </td>
                  <td className="px-3 py-3 text-right text-ink-2 tabular">{accepted_documents}</td>
                  <td className="px-3 py-3 text-right">
                    {pending_review > 0 ? (
                      <Link to={`/review?mode=batch`} className="font-medium text-warn hover:underline tabular">{pending_review}</Link>
                    ) : <span className="text-subtle">0</span>}
                  </td>
                  <td className="px-5 py-3 text-right">
                    <a href={`${WEBSITE_URL}/properties/${p.id}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
                      Listing <ExternalLink className="size-3" aria-hidden />
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {coverage.data?.items.length === 0 && <EmptyState title="No properties match" />}
          {coverage.data && coverage.data.total > 0 && (
            <Pagination className="border-t border-line px-5 py-3" page={coverage.data.page} pageSize={coverage.data.page_size} total={coverage.data.total} onPage={setPage} />
          )}
        </Card>
      )}
    </>
  )
}
