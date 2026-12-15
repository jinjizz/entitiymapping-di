import { Pagination } from '@propdocs/shared/ui/Pagination'
import { FlaskConical, Plus, Power, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { cx, formatNumber, formatRelative } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { SegmentedControl } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { ConnectionRow } from '../../api/platform'
import { useConnections, useConnectorCalls, useSyncConnections, useTestConnection, useUpdateConnection } from '../../api/platform'
import { CheckList } from '../../components/platform/ConfigForm'
import { SourceLogo } from '../../components/SourceLogo'
import { PageHeader } from '../../layout/AppShell'
import { AddConnector } from './AddConnector'

function status(row: ConnectionRow) {
  if (!row.managed) return <Badge tone="ok" dot>Live</Badge>
  if (row.enabled) return <Badge tone="ok" dot>Live</Badge>
  if (row.last_test?.ok) return <Badge tone="info">Tested · off</Badge>
  if (row.last_test) return <Badge tone="bad">Test failed</Badge>
  return <Badge tone="warn">Needs a test</Badge>
}

function ConnectionCard({ row, expanded, onToggle }: { row: ConnectionRow; expanded: boolean; onToggle: () => void }) {
  const test = useTestConnection()
  const update = useUpdateConnection()
  const toast = useToast()
  const location = row.config.site_url || row.config.folder_id || row.config.url || row.config.path || ''
  return (
    <Card className="rounded-xl">
      <div className="flex flex-wrap items-center gap-3 px-4 py-3">
        <span className="flex size-9 items-center justify-center rounded-lg bg-surface shadow-bevel">
          <SourceLogo kind={row.kind} name={row.name} className="size-5" fallback />
        </span>
        <button type="button" onClick={onToggle} className="min-w-0 flex-1 text-left">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-sm font-medium text-ink">{row.name}</p>
            {status(row)}
          </div>
          <p className="truncate text-xs text-muted">
            {row.kind_name}
            {location && <span className="font-mono text-xs"> · {location}</span>}
          </p>
        </button>
        <div className="text-right">
          <p className="text-sm font-medium text-ink tabular">{formatNumber(row.documents)}</p>
          <p className="text-xs text-muted">documents</p>
        </div>
        {row.managed && row.id !== null && (
          <div className="flex gap-2">
            <Button
              size="sm"
              icon={<FlaskConical className="size-3.5" />}
              loading={test.isPending}
              onClick={() =>
                test.mutate(row.id as number, {
                  onSuccess: (r) => {
                    if (!expanded) onToggle()
                    toast.push(r.ok ? 'ok' : 'bad', r.ok ? 'Connection test passed' : 'Connection test failed')
                  },
                  onError: (error) => toast.push('bad', 'Test could not run', error.message),
                })
              }
            >
              Test
            </Button>
            <Button
              size="sm"
              variant={row.enabled ? 'danger' : 'primary'}
              icon={<Power className="size-3.5" />}
              onClick={() =>
                update.mutate(
                  { id: row.id as number, body: { enabled: !row.enabled } },
                  {
                    onSuccess: () => toast.push('ok', row.enabled ? `${row.name} switched off` : `${row.name} is live`, row.enabled ? undefined : 'Its documents arrive on the next sync.'),
                    onError: (error) => toast.push('bad', 'Not changed', error.message),
                  },
                )
              }
            >
              {row.enabled ? 'Switch off' : 'Switch on'}
            </Button>
          </div>
        )}
      </div>
      {expanded && (
        <div className="border-t border-line px-5 py-4">
          {row.last_test ? (
            <>
              <CheckList result={row.last_test} />
              {row.last_test.sample && row.last_test.sample.length > 0 && (
                <ul className="mt-3 space-y-1 text-xs text-muted">
                  {row.last_test.sample.map((s) => (
                    <li key={s.rel_path} className="font-mono">
                      {s.verified ? '✓' : '✗'} {s.rel_path} · {formatNumber(s.size_bytes)} bytes
                    </li>
                  ))}
                </ul>
              )}
            </>
          ) : (
            <p className="text-sm text-muted">
              {row.managed ? 'Not tested yet. Test connects, lists and reads three files; it changes nothing.' : 'Mounted by the deployment; always on.'}
            </p>
          )}
          <p className="mt-3 text-xs text-subtle">Added by {row.created_by}{row.created_at ? ` · ${formatRelative(row.created_at)}` : ''}</p>
        </div>
      )}
    </Card>
  )
}

function CallLog() {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const calls = useConnectorCalls(page, pageSize)
  return (
    <Card className="overflow-hidden rounded-2xl">
      <div className="flex items-center justify-between border-b border-line px-5 py-4">
        <div>
          <h3 className="font-medium text-ink">Every read from your sources</h3>
          <p className="text-sm text-muted">What was read, from which source, and how long it took. Nothing is ever written back.</p>
        </div>
        <Badge tone="info" dot>Live</Badge>
      </div>
      <div>
        {/* Page controls sit above the list, beside its filters. */}
      {calls.data && calls.data.total > 0 && (
        <Pagination
          className="border-b border-line px-5 py-3"
          page={page}
          pageSize={pageSize}
          total={calls.data.total}
          onPage={setPage}
          pageSizes={[10, 25, 50]}
          onPageSize={(size) => { setPageSize(size); setPage(1) }}
        />
      )}
        <table className="w-full text-sm">
          <thead className="bg-canvas text-left text-xs text-muted">
            <tr>
              <th className="px-5 py-2 font-medium">When</th>
              <th className="px-3 py-2 font-medium">Tool</th>
              <th className="px-3 py-2 font-medium">Source</th>
              <th className="px-3 py-2 font-medium">Detail</th>
              <th className="px-5 py-2 text-right font-medium">ms</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {calls.data?.items.map((c) => (
              <tr key={c.id}>
                <td className="px-5 py-2 whitespace-nowrap text-muted">{formatRelative(c.created_at)}</td>
                <td className="px-3 py-2">
                  <span className={cx('font-mono text-xs', c.outcome === 'OK' ? 'text-ink' : 'text-bad')}>{c.tool}</span>
                </td>
                <td className="px-3 py-2 whitespace-nowrap text-ink-2">{c.source && <SourceLogo name={c.source} className="mr-1 inline size-3.5 align-[-3px]" />}{c.source ?? '—'}</td>
                <td className="max-w-xl truncate px-3 py-2 font-mono text-xs text-muted" title={c.detail ?? ''}>{c.detail}</td>
                <td className="px-5 py-2 text-right text-muted tabular">{c.duration_ms.toFixed(0)}</td>
              </tr>
            ))}
            {calls.data?.items.length === 0 && (
              <tr><td colSpan={5} className="px-5 py-8 text-center text-muted">No calls yet. Run the pipeline or test a connector.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export function ConnectorsPage() {
  const connections = useConnections()
  const sync = useSyncConnections()
  const toast = useToast()
  const [params, setParams] = useSearchParams()
  const adding = params.get('add') === '1'
  const setAdding = (value: boolean) => setParams(value ? { add: '1' } : {})
  const [open, setOpen] = useState<string>()
  const view = params.get('view') === 'log' ? 'log' : 'sources'
  return (
    <>
      <PageHeader
        title="Connections"
        description="Where documents come from: SharePoint, Google Drive, a network share or any MCP server. Every read is logged."
        actions={
          <>
            <Button
              icon={<RefreshCw className="size-4" />}
              loading={sync.isPending}
              onClick={() => sync.mutate(undefined, { onSuccess: (r) => toast.push('info', `Sync job #${r.job_id} queued`) })}
            >
              Sync now
            </Button>
            <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setAdding(true)}>
              Add connector
            </Button>
          </>
        }
      />
      <SegmentedControl<'sources' | 'log'> className="mb-4" value={view}
        onChange={(v) => setParams(v === 'log' ? { view: 'log' } : {}, { replace: true })}
        options={[{ value: 'sources', label: 'Sources', count: connections.data?.length }, { value: 'log', label: 'Read log' }]} />
      {view === 'sources' ? (
        <div className="max-w-5xl space-y-2">
          {connections.data?.map((row) => (
            <ConnectionCard
              key={row.name}
              row={row}
              expanded={open === row.name}
              onToggle={() => setOpen((v) => (v === row.name ? undefined : row.name))}
            />
          ))}
        </div>
      ) : <CallLog />}
      {adding && (
        <AddConnector
          onClose={() => setAdding(false)}
          onCreated={() => {
            setAdding(false)
          }}
        />
      )}
    </>
  )
}
