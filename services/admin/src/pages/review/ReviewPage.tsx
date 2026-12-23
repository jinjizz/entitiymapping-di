import { Columns3, RefreshCcw, Rows3 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import type { DocStatus } from '@propdocs/shared/api/types'
import { Button } from '@propdocs/shared/ui/Button'
import { SearchInput, SegmentedControl } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useDocuments, useMetrics, useStartJob } from '../../api/hooks'
import { useAccuracy } from '../../api/matching'
import { DocumentDrawer } from '../../components/DocumentDrawer'
import { DocumentsTable } from '../../components/DocumentsTable'
import { PageHelp } from '../../help/PageHelp'
import { FocusQueue } from './FocusQueue'

type Lane = 'ALL' | 'NEEDS_REVIEW' | 'CONFLICT' | 'SPOT_CHECK'
type Mode = 'focus' | 'batch'

const LANE_STATUSES: Record<Lane, DocStatus[]> = {
  ALL: ['NEEDS_REVIEW', 'CONFLICT'],
  NEEDS_REVIEW: ['NEEDS_REVIEW'],
  CONFLICT: ['CONFLICT'],
  SPOT_CHECK: ['AUTO_ACCEPTED'],
}

function BatchQueue({ statuses, spotCheck, q, onQ }: { statuses: DocStatus[]; spotCheck: boolean; q: string; onQ: (q: string) => void }) {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(50)
  const [openId, setOpenId] = useState<number | null>(null)
  const query = useDocuments({ status: statuses, doc_type: [], spot_check: spotCheck || undefined, q, page, page_size: pageSize })
  return (
    <div className="mx-auto max-w-[1180px] space-y-4 px-4 py-5 sm:px-8 sm:py-6">
      <SearchInput value={q} onChange={(v) => { onQ(v); setPage(1) }} placeholder="File name, address or property code" className="max-w-md" aria-label="Filter queue" />
      <DocumentsTable
        data={query.data}
        loading={query.isLoading}
        selectedId={openId}
        onOpen={setOpenId}
        onPage={setPage}
        onPageSize={(size) => { setPageSize(size); setPage(1) }}
        emptyTitle="Nothing is waiting for you"
      />
      {openId !== null && <DocumentDrawer id={openId} onClose={() => setOpenId(null)} />}
    </div>
  )
}

export function ReviewPage() {
  const [search, setSearch] = useSearchParams()
  const mode: Mode = search.get('mode') === 'batch' ? 'batch' : 'focus'
  const lane = (['NEEDS_REVIEW', 'CONFLICT', 'SPOT_CHECK'].includes(search.get('lane') ?? '') ? search.get('lane') : 'ALL') as Lane
  const [q, setQ] = useState('')
  const metrics = useMetrics()
  const accuracy = useAccuracy()
  const secondPass = useStartJob()
  const toast = useToast()
  const statuses = useMemo(() => LANE_STATUSES[lane], [lane])
  const counts = metrics.data?.by_status ?? {}

  const patch = (key: string, value: string | null) => {
    const next = new URLSearchParams(search)
    if (value) next.set(key, value)
    else next.delete(key)
    setSearch(next, { replace: true })
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2.5 border-b border-line bg-surface px-4 py-3 sm:px-5">
        <h1 className="hidden items-center gap-0.5 text-lg font-medium tracking-tight text-ink lg:flex">Review <PageHelp /></h1>
        <SegmentedControl<Lane>
          value={lane}
          onChange={(v) => patch('lane', v === 'ALL' ? null : v)}
          options={[
            { value: 'ALL', label: 'All', count: (counts.NEEDS_REVIEW ?? 0) + (counts.CONFLICT ?? 0) },
            { value: 'NEEDS_REVIEW', label: 'Not sure', count: counts.NEEDS_REVIEW ?? 0 },
            { value: 'CONFLICT', label: 'Conflicts', count: counts.CONFLICT ?? 0 },
            { value: 'SPOT_CHECK', label: 'Double-check', count: accuracy.data?.waiting ?? 0 },
          ]}
        />
        <div className="hidden items-center gap-2 sm:ml-auto sm:flex">
          <Button
            size="sm"
            variant="ghost"
            icon={<RefreshCcw className="size-3.5" />}
            loading={secondPass.isPending}
            title="Look again at everything waiting, using what your decisions have taught PropDocs"
            onClick={() =>
              secondPass.mutate('RESOLVE', {
                onSuccess: () => toast.push('info', 'Looking again', 'Documents your decisions explain will leave the list.'),
                onError: (error) => toast.push('bad', 'Not started', error.message),
              })
            }
          >
            Match again
          </Button>
          <SegmentedControl<Mode>
            value={mode}
            onChange={(v) => patch('mode', v === 'focus' ? null : v)}
            options={[
              { value: 'focus', label: <><Columns3 className="size-4" aria-hidden /> One by one</> },
              { value: 'batch', label: <><Rows3 className="size-4" aria-hidden /> List</> },
            ]}
          />
        </div>
      </div>
      {lane === 'SPOT_CHECK' && (
        <p className="border-b border-line bg-primary-soft px-4 py-2.5 text-[13px] text-ink-2 sm:px-5">
          PropDocs filed these on its own; they were picked at random. Say whether each is right: this is how you know its real error rate.
        </p>
      )}
      <div className="min-h-0 flex-1 overflow-y-auto">
        {mode === 'focus' ? <FocusQueue statuses={statuses} spotCheck={lane === 'SPOT_CHECK'} q={q} onQ={setQ} /> : <BatchQueue statuses={statuses} spotCheck={lane === 'SPOT_CHECK'} q={q} onQ={setQ} />}
      </div>
    </div>
  )
}
