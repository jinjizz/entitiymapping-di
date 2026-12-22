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
    <div className="mx-auto max-w-[1400px] space-y-4 px-6 py-6">
      <SearchInput value={q} onChange={(v) => { onQ(v); setPage(1) }} placeholder="Filter by file, folder or property code" className="max-w-md" aria-label="Filter queue" />
      <DocumentsTable
        data={query.data}
        loading={query.isLoading}
        selectedId={openId}
        onOpen={setOpenId}
        onPage={setPage}
        onPageSize={(size) => { setPageSize(size); setPage(1) }}
        emptyTitle="The review queue is empty"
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
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-surface px-6 py-3">
        <SegmentedControl<Lane>
          value={lane}
          onChange={(v) => patch('lane', v === 'ALL' ? null : v)}
          options={[
            { value: 'ALL', label: 'All open', count: (counts.NEEDS_REVIEW ?? 0) + (counts.CONFLICT ?? 0) },
            { value: 'NEEDS_REVIEW', label: 'Needs review', count: counts.NEEDS_REVIEW ?? 0 },
            { value: 'CONFLICT', label: 'Conflicts', count: counts.CONFLICT ?? 0 },
            { value: 'SPOT_CHECK', label: 'Spot checks', count: accuracy.data?.waiting ?? 0 },
          ]}
        />
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            icon={<RefreshCcw className="size-3.5" />}
            loading={secondPass.isPending}
            title="Re-score open items with everything reviewers have taught the engine (learned aliases, verified duplicates)"
            onClick={() =>
              secondPass.mutate('RESOLVE', {
                onSuccess: (job) => toast.push('info', `Second pass queued (job #${job.id})`, 'Open items are re-scored with learned aliases and verified duplicates.'),
                onError: (error) => toast.push('bad', 'Could not start second pass', error.message),
              })
            }
          >
            Run second pass
          </Button>
          <SegmentedControl<Mode>
            value={mode}
            onChange={(v) => patch('mode', v === 'focus' ? null : v)}
            options={[
              { value: 'focus', label: <><Columns3 className="size-4" aria-hidden /> Focus</> },
              { value: 'batch', label: <><Rows3 className="size-4" aria-hidden /> Batch</> },
            ]}
          />
        </div>
      </div>
      {lane === 'SPOT_CHECK' && (
        <p className="border-b border-line bg-canvas px-6 py-2 text-xs text-muted">
          These were filed automatically and picked at random. Confirm or correct each one: it is how the real error rate is measured.
        </p>
      )}
      <div className="min-h-0 flex-1 overflow-y-auto">
        {mode === 'focus' ? <FocusQueue statuses={statuses} spotCheck={lane === 'SPOT_CHECK'} q={q} onQ={setQ} /> : <BatchQueue statuses={statuses} spotCheck={lane === 'SPOT_CHECK'} q={q} onQ={setQ} />}
      </div>
    </div>
  )
}
