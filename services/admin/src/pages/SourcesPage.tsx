import { Cloud, FolderTree, HardDrive } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

import type { SourceInfo } from '@propdocs/shared/api/types'
import { formatNumber, formatRelative, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card, DefinitionList } from '@propdocs/shared/ui/Card'
import { ErrorState, ProgressBar, Skeleton } from '@propdocs/shared/ui/Feedback'

import { useSources } from '../api/hooks'
import { PageHeader } from '../layout/AppShell'

const PLANNED: { name: string; icon: LucideIcon; detail: string }[] = [
  { name: 'SharePoint Online (Microsoft Graph)', icon: Cloud, detail: 'Delta queries per document library; the delta token is the sync cursor. App-only auth with Sites.Selected.' },
  { name: 'Google Drive', icon: Cloud, detail: 'Changes API with a saved page token per shared drive; service account with domain-wide delegation.' },
]

function SourceCard({ source }: { source: SourceInfo }) {
  const resolved = source.documents - source.errors - source.pending_review
  return (
    <Card className="p-5">
      <div className="flex items-start gap-3">
        <span className="flex size-10 items-center justify-center rounded-lg bg-primary-soft text-primary"><FolderTree className="size-5" aria-hidden /></span>
        <div className="min-w-0 flex-1">
          <p className="font-medium text-ink">{source.name}</p>
          <p className="truncate font-mono text-xs text-muted" title={source.root}>{source.root}</p>
        </div>
        <Badge tone="ok" dot>Connected</Badge>
      </div>
      <ProgressBar className="mt-5" value={source.documents ? resolved / source.documents : 0} tone="ok" />
      <p className="mt-1.5 text-xs text-muted">{formatNumber(resolved)} of {formatNumber(source.documents)} documents settled</p>
      <DefinitionList
        className="mt-3"
        items={[
          ['Connector', titleCase(source.kind)],
          ['Last sync', formatRelative(source.last_synced_at)],
          ['Documents', formatNumber(source.documents)],
          ['Waiting for review', formatNumber(source.pending_review)],
          ['Unreadable', <span key="e" className={source.errors ? 'text-bad' : ''}>{formatNumber(source.errors)}</span>],
        ]}
      />
    </Card>
  )
}

export function SourcesPage() {
  const sources = useSources()
  return (
    <>
      <PageHeader
        title="Sources"
        description="Repositories the engine reads from. Every connector implements the same contract: list files with a content hash, then fetch bytes. Changed hashes are re-processed; vanished files are unpublished."
      />
      {sources.isError ? (
        <ErrorState error={sources.error} onRetry={() => sources.refetch()} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {sources.data ? sources.data.map((s) => <SourceCard key={s.id} source={s} />) : [0, 1].map((i) => <Skeleton key={i} className="h-72" />)}
        </div>
      )}
      <h3 className="mt-10 mb-3 text-sm font-medium text-ink">Production connectors</h3>
      <div className="grid gap-4 lg:grid-cols-2">
        {PLANNED.map(({ name, icon: Icon, detail }) => (
          <Card key={name} className="flex gap-3 p-5">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-ink/5 text-muted"><Icon className="size-5" aria-hidden /></span>
            <div>
              <div className="flex items-center gap-2">
                <p className="font-medium text-ink">{name}</p>
                <Badge>Interface ready</Badge>
              </div>
              <p className="mt-1 text-sm text-muted">{detail}</p>
            </div>
          </Card>
        ))}
        <Card className="flex gap-3 p-5 lg:col-span-2">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-ink/5 text-muted"><HardDrive className="size-5" aria-hidden /></span>
          <p className="text-sm text-muted">
            The demo sources are local folders that mirror a SharePoint library and a shared Drive, including their mess:
            inconsistent naming, misfiled folders, scans, truncated uploads and duplicates copied between systems.
          </p>
        </Card>
      </div>
    </>
  )
}
