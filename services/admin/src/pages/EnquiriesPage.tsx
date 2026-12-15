import { Building2, Mail, MessageSquareText, Phone } from 'lucide-react'
import { useEffect, useState } from 'react'

import { cx, formatRelative } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { EmptyState, Spinner } from '@propdocs/shared/ui/Feedback'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { Enquiry, EnquiryStatus } from '../api/access'
import { useAccess, useEnquiries, useUpdateEnquiry } from '../api/access'
import { PageHeader } from '../layout/AppShell'

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'
const PAGE_SIZES = [10, 25, 50]
const TABS: { value: EnquiryStatus | ''; label: string }[] = [
  { value: 'NEW', label: 'New' },
  { value: 'CONTACTED', label: 'Contacted' },
  { value: 'CLOSED', label: 'Closed' },
  { value: '', label: 'All' },
]
const TOPICS: Record<Enquiry['topic'], string> = {
  LEASING: 'Leasing', TOUR: 'Tour request', DOCUMENTS: 'Documents', GENERAL: 'General',
}
const STATUS_TONE: Record<EnquiryStatus, 'warn' | 'info' | 'neutral'> = { NEW: 'warn', CONTACTED: 'info', CLOSED: 'neutral' }
const STATUS_LABEL: Record<EnquiryStatus, string> = { NEW: 'New', CONTACTED: 'Contacted', CLOSED: 'Closed' }

function Detail({ enquiry, canEdit }: { enquiry: Enquiry; canEdit: boolean }) {
  const update = useUpdateEnquiry()
  const toast = useToast()
  const [note, setNote] = useState(enquiry.note ?? '')
  useEffect(() => setNote(enquiry.note ?? ''), [enquiry.id, enquiry.note])
  const move = (status: EnquiryStatus) =>
    update.mutate(
      { id: enquiry.id, status, note },
      {
        onSuccess: () => toast.push('ok', `Marked ${STATUS_LABEL[status].toLowerCase()}`),
        onError: (e) => toast.push('bad', 'Not saved', e.message),
      },
    )
  return (
    <article className="rounded-2xl bg-surface p-6 shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-medium text-ink">{enquiry.name}</h3>
          <p className="text-sm text-muted">{enquiry.company ?? 'No company given'} · {formatRelative(enquiry.created_at)}</p>
        </div>
        <Badge tone={STATUS_TONE[enquiry.status]} dot>{STATUS_LABEL[enquiry.status]}</Badge>
      </div>
      <dl className="mt-5 grid gap-3 text-sm sm:grid-cols-2">
        <div className="flex items-center gap-2 text-ink-2">
          <Mail className="size-4 text-subtle" aria-hidden />
          <a href={`mailto:${enquiry.email}?subject=${encodeURIComponent('Your enquiry to Northgate Industrial')}`} className="text-primary hover:underline">{enquiry.email}</a>
        </div>
        {enquiry.phone && (
          <div className="flex items-center gap-2 text-ink-2">
            <Phone className="size-4 text-subtle" aria-hidden /> <a href={`tel:${enquiry.phone}`} className="hover:underline">{enquiry.phone}</a>
          </div>
        )}
        <div className="flex items-center gap-2 text-ink-2">
          <MessageSquareText className="size-4 text-subtle" aria-hidden /> {TOPICS[enquiry.topic]}
        </div>
        {enquiry.property_code && (
          <div className="flex items-center gap-2 text-ink-2">
            <Building2 className="size-4 text-subtle" aria-hidden />
            <a href={`${WEBSITE_URL}/?q=${encodeURIComponent(enquiry.property_code)}#results`} target="_blank" rel="noreferrer" className="font-mono text-xs text-primary hover:underline">
              {enquiry.property_code}
            </a>
          </div>
        )}
      </dl>
      <p className="mt-5 rounded-xl bg-canvas p-4 text-sm leading-6 whitespace-pre-line text-ink-2">{enquiry.message}</p>
      <label className="mt-5 block">
        <span className="text-xs font-medium text-ink-2">Internal note (not sent to the person)</span>
        <textarea
          value={note}
          maxLength={400}
          rows={2}
          disabled={!canEdit}
          onChange={(e) => setNote(e.target.value)}
          className="mt-1 w-full resize-y rounded-lg bg-surface px-3 py-2 text-sm text-ink shadow-card-strong outline-none ring-inset focus:ring-2 focus:ring-primary"
        />
      </label>
      {canEdit && (
        <div className="mt-4 flex flex-wrap gap-2">
          {enquiry.status !== 'CONTACTED' && <Button size="sm" variant="primary" loading={update.isPending} onClick={() => move('CONTACTED')}>Mark contacted</Button>}
          {enquiry.status !== 'CLOSED' && <Button size="sm" loading={update.isPending} onClick={() => move('CLOSED')}>Close</Button>}
          {enquiry.status !== 'NEW' && <Button size="sm" variant="ghost" onClick={() => move('NEW')}>Reopen</Button>}
        </div>
      )}
      {enquiry.handled_by && <p className="mt-4 text-xs text-subtle">Last updated by {enquiry.handled_by} · {formatRelative(enquiry.updated_at)}</p>}
    </article>
  )
}

export function EnquiriesPage() {
  const [status, setStatus] = useState<EnquiryStatus | ''>('NEW')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const [selected, setSelected] = useState<number | null>(null)
  const { can } = useAccess()
  const query = useEnquiries(status, true, page, pageSize)
  const items = query.data?.items ?? []
  const current = items.find((e) => e.id === selected) ?? items[0]

  return (
    <>
      <PageHeader title="Enquiries" description="Messages from the website's contact form and Request a tour buttons. Reply by email or phone, then mark them here." />
      <div className="mb-4 flex flex-wrap gap-1 rounded-xl bg-surface p-1 shadow-card" role="tablist">
        {TABS.map((tab) => (
          <button
            key={tab.label}
            type="button"
            role="tab"
            aria-selected={status === tab.value}
            onClick={() => {
              setStatus(tab.value)
              setPage(1)
              setSelected(null)
            }}
            className={cx('rounded-lg px-3.5 py-1.5 text-sm font-medium transition', status === tab.value ? 'bg-primary text-white shadow-card' : 'text-muted hover:bg-hover hover:text-ink')}
          >
            {tab.label}
            {tab.value && query.data && <span className="ml-1.5 tabular opacity-75">{query.data.counts[tab.value]}</span>}
          </button>
        ))}
      </div>
      {!query.data ? (
        <Spinner />
      ) : items.length === 0 ? (
        <EmptyState icon={<MessageSquareText className="size-5" />} title="Nothing here" description="New enquiries from the website appear here as soon as they are sent." className="rounded-2xl bg-surface shadow-card" />
      ) : (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
          <div>
            {/* Page controls sit above the list, beside its filters. */}
            <Pagination
              className="mb-3"
              page={page}
              pageSize={pageSize}
              total={query.data.total}
              onPage={setPage}
              pageSizes={PAGE_SIZES}
              onPageSize={(size) => {
                setPageSize(size)
                setPage(1)
              }}
            />
            <ul className="divide-y divide-line overflow-hidden rounded-2xl bg-surface shadow-card">
              {items.map((e) => (
                <li key={e.id}>
                  <button
                    type="button"
                    onClick={() => setSelected(e.id)}
                    className={cx('flex w-full items-start gap-3 px-4 py-3.5 text-left transition hover:bg-hover', current?.id === e.id && 'bg-primary-soft/60')}
                  >
                    <span className={cx('mt-1.5 size-2 shrink-0 rounded-full', e.status === 'NEW' ? 'bg-warn' : 'bg-line-strong')} aria-hidden />
                    <span className="min-w-0 flex-1">
                      <span className="flex justify-between gap-2">
                        <span className="truncate font-medium text-ink">{e.name}</span>
                        <span className="shrink-0 text-xs text-subtle">{formatRelative(e.created_at)}</span>
                      </span>
                      <span className="block truncate text-xs text-muted">{TOPICS[e.topic]}{e.property_code ? ` · ${e.property_code}` : ''}</span>
                      <span className="mt-1 block truncate text-sm text-ink-2">{e.message}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
          {current && <Detail enquiry={current} canEdit={can('enquiries', 'write')} />}
        </div>
      )}
    </>
  )
}
