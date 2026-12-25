import { CircleCheck, TriangleAlert } from 'lucide-react'

import type { SystemStatus } from '@propdocs/shared/api/types'
import { cx, formatNumber } from '@propdocs/shared/lib/format'
import { ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'

import { useSystem } from '../api/hooks'
import type { ConnectionRow, ProviderView } from '../api/platform'
import { useConnections, useIdentity } from '../api/platform'
import { providerName } from '../components/platform/ProviderMark'
import { sourceBrand } from '../components/SourceLogo'
import { apiUrl, storageConsoleUrl } from '../lib/links'
import { PageHeader } from '../layout/PageHeader'
import { ServiceGroup, ServiceRow } from './system/ServiceRow'
import type { Health } from './system/ServiceRow'

/* Every service PropDocs runs on, what it does here, and whether it works. Logos name the product; credits are in
 * /integrations/CREDITS.txt. */

const OWN = '/favicon.svg'
const LOGO = (name: string) => `/integrations/${name}.svg`

/** What is broken, in the words someone would use to report it. */
function problems(s: SystemStatus): string[] {
  return [
    !s.database.healthy && 'The database is not answering, so nothing can be read or saved.',
    !s.engine.healthy && 'No engine worker is online, so new documents are not being filed.',
    s.storage && !s.storage.ok && 'Document storage is not answering. PDFs are read from the sources until it is back.',
    s.orchestrator?.healthy === false && 'Airflow is not answering, so runs do not start by themselves. “Run now” still works.',
    s.cache.configured && !s.cache.healthy && 'The shared cache is not answering. The website still works, a little slower.',
    s.database.dialect === 'postgresql' && !s.row_security.active && 'The database is not yet guarding unpublished documents by itself. PropDocs still does.',
    !s.search.healthy && 'Search is down. The website searches the database instead, without forgiving typos.',
  ].filter((p): p is string => Boolean(p))
}

function Summary({ s }: { s: SystemStatus }) {
  const wrong = problems(s)
  const fine = wrong.length === 0
  return (
    <section className="mb-4 flex items-start gap-4 rounded-2xl bg-surface p-5 shadow-card sm:p-6">
      <span className={cx('flex size-11 shrink-0 items-center justify-center rounded-full', fine ? 'bg-ok-soft text-ok' : 'bg-bad-soft text-bad')}>
        {fine ? <CircleCheck className="size-6" aria-hidden /> : <TriangleAlert className="size-6" aria-hidden />}
      </span>
      <div>
        <h2 className="text-lg font-medium tracking-tight text-ink">{fine ? 'Everything is working' : wrong.length === 1 ? 'One thing needs attention' : `${wrong.length} things need attention`}</h2>
        {fine ? <p className="text-sm text-muted">Checked every 10 seconds.</p> : <ul className="mt-1 space-y-1 text-sm text-ink-2">{wrong.map((w) => <li key={w}>{w}</li>)}</ul>}
      </div>
    </section>
  )
}

function engineDetail(s: SystemStatus): string {
  const alive = s.engine.workers.filter((w) => w.alive)
  const busy = alive.filter((w) => w.current_job_id).length
  const online = alive.length === 1 ? '1 worker online' : `${alive.length} workers online`
  return [online, busy > 0 && `${busy} busy`, s.engine.queued_jobs > 0 && `${s.engine.queued_jobs} waiting to start`].filter(Boolean).join(', ')
}

function sourceHealth(row: ConnectionRow): [Health, string] {
  if (!row.managed || row.enabled) return ['ok', 'Connected']
  if (row.last_test?.ok) return ['off', 'Switched off']
  if (row.last_test) return ['bad', 'Test failed']
  return ['warn', 'Needs a test']
}

function Services({ s, sources, providers }: { s: SystemStatus; sources: ConnectionRow[]; providers: ProviderView[] }) {
  const s3 = s.storage?.kind === 's3'
  const airflow = s.orchestrator?.scheduler === 'airflow'
  const openSearch = s.search.backend === 'OPENSEARCH' || s.search.backend !== 'DB'
  return (
    <div className="space-y-4">
      <Summary s={s} />
      <ServiceGroup title="Core services">
        <ServiceRow logo={OWN} name="Engine" product="PropDocs" health={s.engine.healthy ? 'ok' : 'bad'} detail={engineDetail(s)}
          usedFor="Reads each document and works out where it belongs." href="/jobs" hrefLabel="Runs" />
        <ServiceRow logo={airflow ? LOGO('airflow') : OWN} name="Schedule" product={airflow ? 'Apache Airflow' : 'Built into the engine'}
          health={s.orchestrator?.healthy === false ? 'bad' : 'ok'} detail={s.orchestrator?.healthy === false ? s.orchestrator.detail : undefined}
          usedFor={airflow ? 'Starts the runs, tries failed steps again and keeps the order.' : 'Starts a run at a fixed interval.'}
          href={airflow ? s.orchestrator?.url : undefined} hrefLabel="Airflow" />
        <ServiceRow logo={LOGO('postgresql')} name="Database" product={s.database.dialect === 'postgresql' ? 'PostgreSQL' : 'SQLite'} health={s.database.healthy ? 'ok' : 'bad'}
          detail={s.database.detail ?? (s.database.dialect === 'postgresql' ? <span title={s.row_security.detail}>{s.row_security.active ? 'Hides unpublished documents from the website by itself' : s.row_security.detail}</span> : undefined)}
          usedFor="Holds the properties, the documents and every decision." />
        <ServiceRow logo={OWN} name="Cache" product={s.cache.configured ? 'Valkey' : ''} health={!s.cache.configured ? 'off' : s.cache.healthy ? 'ok' : 'warn'} status={s.cache.configured ? undefined : 'Not used'}
          detail={s.cache.healthy ? undefined : s.cache.detail} usedFor="Remembers answers for the website, and counts requests, for all servers together." />
        <ServiceRow logo={s3 ? LOGO('minio') : OWN} name="Document storage" product={s3 ? 'S3 storage' : 'Folder on this server'} health={s.storage ? (s.storage.ok ? 'ok' : 'bad') : 'off'}
          detail={s.storage?.error} usedFor="Keeps one copy of every original file." href={s3 ? storageConsoleUrl() : undefined} hrefLabel="Open" />
        <ServiceRow logo={openSearch ? LOGO('opensearch') : LOGO('postgresql')} name="Search" product={openSearch ? 'OpenSearch' : 'In the database'}
          health={s.search.healthy || !openSearch ? 'ok' : 'warn'} detail={s.search.healthy ? undefined : s.search.detail} usedFor={openSearch ? 'Finds properties on the website, typos included.' : 'Finds properties on the website.'} />
        <ServiceRow logo={LOGO('fastapi')} name="API" product="FastAPI" health={s.api.healthy ? 'ok' : 'bad'}
          usedFor="Serves this console and the website, and answers AI tools." href={s.api.reference ? `${apiUrl()}/docs` : undefined} hrefLabel="Reference" />
        <ServiceRow logo={LOGO('datahub')} name="Data catalogue" product="DataHub format" health="info" usedFor="Describes the data for other teams, after every run." href="/settings?tab=config&open=catalogue" hrefLabel="Set up" />
      </ServiceGroup>

      <ServiceGroup title="Sources" hint="PropDocs only ever reads from them, and every read is logged.">
        {sources.map((row) => {
          const brand = sourceBrand(row.kind, row.name)
          const [health, status] = sourceHealth(row)
          return <ServiceRow key={row.name} logo={brand.logo ?? OWN} name={row.name} product="" health={health} status={status} usedFor={`${formatNumber(row.documents)} documents from here.`} href="/connectors" hrefLabel="Manage" />
        })}
      </ServiceGroup>

      <ServiceGroup title="Sign-in" hint="The company accounts people open this console with.">
        {providers.map((p) => (
          <ServiceRow key={p.id} logo={p.id === 'ENTRA' ? LOGO('microsoft') : p.id === 'GOOGLE' ? LOGO('google') : OWN} name={providerName(p.id)} product={p.name}
            health={p.enabled ? 'ok' : 'off'} status={p.enabled ? 'On' : 'Not set up'} usedFor={p.enabled ? 'People sign in with their work account.' : 'Not connected yet.'}
            href="/settings?tab=sso" hrefLabel={p.enabled ? 'Settings' : 'Set up'} />
        ))}
      </ServiceGroup>
    </div>
  )
}

export function SystemPage() {
  const system = useSystem()
  const connections = useConnections()
  const identity = useIdentity()
  return (
    <>
      <PageHeader title="System health" description="Is everything PropDocs depends on working?" />
      {system.isError ? <ErrorState error={system.error} onRetry={() => system.refetch()} />
        : !system.data ? <div className="space-y-4"><Skeleton className="h-24" /><Skeleton className="h-96" /></div>
          : <Services s={system.data} sources={connections.data ?? []} providers={identity.data?.providers ?? []} />}
    </>
  )
}
