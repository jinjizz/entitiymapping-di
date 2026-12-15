import { useState } from 'react'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { Bot, KeyRound, ScrollText, Users } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'

import { cx, formatDateTime, titleCase } from '@propdocs/shared/lib/format'
import { Card } from '@propdocs/shared/ui/Card'

import { useEvents } from '../../api/platform'
import { PageHeader } from '../../layout/AppShell'
import { AccessTab } from './AccessTab'
import { McpTab } from './McpTab'
import { SsoTab } from './SsoTab'

const TABS = [
  { id: 'sso', label: 'Company sign-in', icon: KeyRound },
  { id: 'access', label: 'Access & people', icon: Users },
  { id: 'mcp', label: 'Access keys for AI tools', icon: Bot },
  { id: 'activity', label: 'Settings history', icon: ScrollText },
] as const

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
      <table className="w-full text-sm">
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
            <tr><td colSpan={4} className="px-6 py-8 text-center text-muted">No configuration changes yet.</td></tr>
          )}
        </tbody>
      </table>
    </Card>
  )
}

export function SettingsPage() {
  const [params, setParams] = useSearchParams()
  const tab = TABS.find((t) => t.id === params.get('tab'))?.id ?? 'sso'
  return (
    <>
      <PageHeader
        title="Settings"
        description="Who can sign in, how machines connect, and a log of every configuration change."
      />
      <div className="mb-6 flex gap-1 overflow-x-auto overflow-y-hidden border-b border-line" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setParams({ tab: t.id })}
            className={cx(
              '-mb-px flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium whitespace-nowrap transition-colors',
              tab === t.id ? 'border-primary text-primary' : 'border-transparent text-muted hover:text-ink',
            )}
          >
            <t.icon className="size-4" /> {t.label}
          </button>
        ))}
      </div>
      {tab === 'sso' && <SsoTab />}
      {tab === 'access' && <AccessTab />}
      {tab === 'mcp' && <McpTab />}
      {tab === 'activity' && <ActivityTab />}
    </>
  )
}
