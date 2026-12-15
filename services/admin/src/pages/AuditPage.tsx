import { useState } from 'react'

import { formatDateTime, formatScore, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SearchInput, SegmentedControl } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'

import { useAudit } from '../api/hooks'
import { DocumentDrawer } from '../components/DocumentDrawer'
import { PageHeader } from '../layout/AppShell'

type Method = 'ALL' | 'HUMAN' | 'AUTO'

export function AuditPage() {
  const [page, setPage] = useState(1)
  const [method, setMethod] = useState<Method>('ALL')
  const [actor, setActor] = useState('')
  const [openId, setOpenId] = useState<number | null>(null)
  const audit = useAudit(page, { method: method === 'ALL' ? undefined : method, actor: actor || undefined })

  return (
    <>
      <PageHeader
        title="Audit log"
        description="Append-only record of every engine routing decision and every human approval, correction and discard, with actor and timestamp."
      />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <SegmentedControl<Method>
          value={method}
          onChange={(v) => { setMethod(v); setPage(1) }}
          options={[{ value: 'ALL', label: 'All' }, { value: 'HUMAN', label: 'Reviewers' }, { value: 'AUTO', label: 'Engine' }]}
        />
        <SearchInput value={actor} onChange={(v) => { setActor(v); setPage(1) }} placeholder="Filter by actor" className="w-64" aria-label="Filter by actor" />
      </div>
      {audit.isError ? (
        <ErrorState error={audit.error} onRetry={() => audit.refetch()} />
      ) : (
        <Card className="overflow-hidden">
          {/* Page controls sit above the list, beside its filters. */}
          {audit.data && audit.data.total > 0 && (
            <Pagination className="border-b border-line px-5 py-3" page={audit.data.page} pageSize={audit.data.page_size} total={audit.data.total} onPage={setPage} />
          )}
          <table className="w-full text-sm">
            <thead className="border-b border-line bg-canvas/60 text-left text-xs text-muted">
              <tr>
                <th className="px-5 py-2.5 font-medium">When</th>
                <th className="px-3 py-2.5 font-medium">Action</th>
                <th className="px-3 py-2.5 font-medium">Actor</th>
                <th className="px-3 py-2.5 font-medium">Document</th>
                <th className="px-3 py-2.5 font-medium">Transition</th>
                <th className="px-3 py-2.5 font-medium">Score</th>
                <th className="px-5 py-2.5 font-medium">Note</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {!audit.data && Array.from({ length: 10 }, (_, i) => <tr key={i}><td colSpan={7} className="px-5 py-3"><Skeleton className="h-5" /></td></tr>)}
              {audit.data?.items.map((e) => (
                <tr key={e.id} className="hover:bg-hover">
                  <td className="px-5 py-2.5 text-xs whitespace-nowrap text-muted">{formatDateTime(e.created_at)}</td>
                  <td className="px-3 py-2.5"><Badge tone={e.method === 'HUMAN' ? 'info' : 'neutral'}>{titleCase(e.action)}</Badge></td>
                  <td className="px-3 py-2.5 text-ink-2">{e.actor}</td>
                  <td className="px-3 py-2.5">
                    <button type="button" onClick={() => setOpenId(e.document_id)} className="font-medium text-primary hover:underline">#{e.document_id}</button>
                  </td>
                  <td className="px-3 py-2.5 text-xs whitespace-nowrap text-muted">
                    {e.from_status ? titleCase(e.from_status) : '—'} → {e.to_status ? titleCase(e.to_status) : '—'}
                  </td>
                  <td className="px-3 py-2.5 text-xs tabular">{formatScore(e.score)}</td>
                  <td className="max-w-xs px-5 py-2.5 text-xs text-muted"><p className="truncate" title={e.note ?? ''}>{e.note ?? ''}</p></td>
                </tr>
              ))}
            </tbody>
          </table>
          {audit.data?.items.length === 0 && <EmptyState title="No audit entries match" />}
        </Card>
      )}
      {openId !== null && <DocumentDrawer id={openId} onClose={() => setOpenId(null)} />}
    </>
  )
}
