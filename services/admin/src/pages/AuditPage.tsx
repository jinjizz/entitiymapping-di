import { UserRound } from 'lucide-react'
import { useState } from 'react'

import type { AuditEntry } from '@propdocs/shared/api/types'
import { formatDateTime, formatRelative, titleCase } from '@propdocs/shared/lib/format'
import { Card } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SearchInput, SegmentedControl } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'

import { useAudit } from '../api/hooks'
import { DocumentDrawer } from '../components/DocumentDrawer'
import { PageHeader } from '../layout/PageHeader'

type Method = 'ALL' | 'HUMAN' | 'AUTO'

/* What was done, as the middle of a sentence: "<who> <did> <document> <where>". */
const DID: Record<string, [string, string?]> = {
  AUTO_ACCEPT: ['filed', 'under'],
  ROUTE_REVIEW: ['asked a person about', 'maybe'],
  ROUTE_REJECT: ['found no property for'],
  FLAG_CONFLICT: ['found a conflict on', 'for'],
  EXTRACT_ERROR: ['could not read'],
  HUMAN_APPROVE: ['approved', 'for'],
  HUMAN_CORRECT: ['moved', 'to'],
  HUMAN_DISCARD: ['discarded'],
  HUMAN_ADD: ['also filed', 'under'],
  HUMAN_REMOVE: ['took', 'off'],
  SUPERSEDE: ['replaced with a newer version', 'for'],
  SOURCE_REMOVED: ['noticed the source no longer has'],
  SOURCE_CHANGED: ['found a new version of'],
}
const ENGINE = 'resolver-engine'

function Sentence({ entry, onOpen }: { entry: AuditEntry; onOpen: () => void }) {
  const [did, where] = DID[entry.action] ?? [titleCase(entry.action).toLowerCase()]
  return (
    <p className="min-w-0 text-sm leading-6 text-muted">
      <span className="font-medium text-ink">{entry.actor.startsWith(ENGINE) ? 'PropDocs' : entry.actor}</span> {did}{' '}
      <button type="button" onClick={onOpen} className="max-w-full cursor-pointer text-left font-medium [overflow-wrap:anywhere] text-ink underline-offset-2 hover:text-primary hover:underline">
        {entry.document_name ?? `document ${entry.document_id}`}
      </button>
      {where && entry.property_address && <> {where} <span className="text-ink-2">{entry.property_address}</span></>}
    </p>
  )
}

/** Every decision, by PropDocs or by a person, as a sentence. Open one to see the document and the evidence. */
export function AuditPage() {
  const [page, setPage] = useState(1)
  const [method, setMethod] = useState<Method>('ALL')
  const [actor, setActor] = useState('')
  const [openId, setOpenId] = useState<number | null>(null)
  const audit = useAudit(page, { method: method === 'ALL' ? undefined : method, actor: actor || undefined })

  return (
    <>
      <PageHeader title="Activity" description="Every decision about a document: who made it, and when. Nothing here can be edited or deleted." />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <SegmentedControl<Method>
          value={method}
          onChange={(v) => { setMethod(v); setPage(1) }}
          options={[{ value: 'ALL', label: 'Everything' }, { value: 'HUMAN', label: 'People' }, { value: 'AUTO', label: 'PropDocs' }]}
        />
        <SearchInput value={actor} onChange={(v) => { setActor(v); setPage(1) }} placeholder="Find a person by email" className="w-full sm:w-64" aria-label="Find a person by email" />
      </div>
      {audit.isError ? (
        <ErrorState error={audit.error} onRetry={() => audit.refetch()} />
      ) : (
        <Card className="overflow-hidden">
          {audit.data && audit.data.total > 0 && (
            <Pagination className="border-b border-line px-4 py-3 sm:px-5" page={audit.data.page} pageSize={audit.data.page_size} total={audit.data.total} onPage={setPage} />
          )}
          <ul className="divide-y divide-line">
            {!audit.data && Array.from({ length: 10 }, (_, i) => <li key={i} className="px-5 py-3"><Skeleton className="h-6" /></li>)}
            {audit.data?.items.map((e) => (
              <li key={e.id} className="flex items-start gap-3 px-4 py-3 sm:px-5">
                {e.method === 'HUMAN'
                  ? <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary"><UserRound className="size-3.5" aria-label="A person" /></span>
                  : <img src="/favicon.svg" alt="PropDocs" className="mt-0.5 size-6 shrink-0" />}
                <span className="min-w-0 flex-1"><Sentence entry={e} onOpen={() => setOpenId(e.document_id)} /></span>
                <span className="shrink-0 pt-0.5 text-[13px] text-muted" title={formatDateTime(e.created_at)}>{formatRelative(e.created_at)}</span>
              </li>
            ))}
          </ul>
          {audit.data?.items.length === 0 && <EmptyState title="Nothing matches" description="Try another name, or show everything." />}
        </Card>
      )}
      {openId !== null && <DocumentDrawer id={openId} onClose={() => setOpenId(null)} />}
    </>
  )
}
