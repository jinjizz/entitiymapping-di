import { useState } from 'react'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { useSearchParams } from 'react-router-dom'

import { formatDateTime, titleCase } from '@propdocs/shared/lib/format'
import { Card } from '@propdocs/shared/ui/Card'
import { SegmentedControl } from '@propdocs/shared/ui/Form'

import { useEvents } from '../../api/platform'
import { PageHeader } from '../../layout/PageHeader'
import { AccessTab } from './AccessTab'
import { ConfigurationTab } from './ConfigurationTab'
import { McpTab } from './McpTab'
import { SsoTab } from './SsoTab'

const TABS = [
  { value: 'config', label: 'Configuration' },
  { value: 'sso', label: 'Sign-in' },
  { value: 'access', label: 'People' },
  { value: 'mcp', label: 'AI tools' },
  { value: 'activity', label: 'History' },
] as const
type Tab = (typeof TABS)[number]['value']

function ActivityTab() {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const events = useEvents(page, pageSize)
  return (
    <Card className="overflow-hidden rounded-2xl">
      {/* Page controls sit above the list, beside its filters. */}
      {events.data && events.data.total > 0 && (
        <Pagination
          className="border-b border-line px-6 py-3"
          page={page}
          pageSize={pageSize}
          total={events.data.total}
          onPage={setPage}
          pageSizes={[10, 25, 50]}
          onPageSize={(size) => { setPageSize(size); setPage(1) }}
        />
      )}
      <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-sm">
        <thead className="bg-canvas text-left text-xs text-muted">
          <tr>
            <th className="px-6 py-2.5 font-medium">When</th>
            <th className="px-3 py-2.5 font-medium">Change</th>
            <th className="px-3 py-2.5 font-medium">Who</th>
            <th className="px-6 py-2.5 font-medium">Target</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {events.data?.items.map((e) => (
            <tr key={e.id}>
              <td className="px-6 py-2.5 whitespace-nowrap text-muted tabular">{formatDateTime(e.created_at)}</td>
              <td className="px-3 py-2.5 font-medium text-ink">{titleCase(e.action)}</td>
              <td className="px-3 py-2.5 text-ink-2">{e.actor}</td>
              <td className="px-6 py-2.5 text-ink-2">
                {e.target}
                {e.detail && <span className="text-muted"> · {e.detail}</span>}
              </td>
            </tr>
          ))}
          {events.data?.items.length === 0 && (
            <tr><td colSpan={4} className="px-6 py-8 text-center text-muted">Nothing has been changed yet.</td></tr>
          )}
        </tbody>
      </table></div>
    </Card>
  )
}

export function SettingsPage() {
  const [params, setParams] = useSearchParams()
  const tab = TABS.find((t) => t.value === params.get('tab'))?.value ?? 'config'
  return (
    <>
      <PageHeader
        title="Settings"
        description="How PropDocs is set up, who can sign in, and which AI tools may read the data."
      />
      <SegmentedControl<Tab> className="mb-5" value={tab} onChange={(t) => setParams({ tab: t }, { replace: true })} options={[...TABS]} />
      {tab === 'config' && <ConfigurationTab />}
      {tab === 'sso' && <SsoTab />}
      {tab === 'access' && <AccessTab />}
      {tab === 'mcp' && <McpTab />}
      {tab === 'activity' && <ActivityTab />}
    </>
  )
}
