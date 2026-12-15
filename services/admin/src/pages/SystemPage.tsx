import { useSearchParams } from 'react-router-dom'

import type { SystemStatus } from '@propdocs/shared/api/types'
import { formatNumber, formatRelative } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card } from '@propdocs/shared/ui/Card'
import { ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SegmentedControl } from '@propdocs/shared/ui/Form'

import { useSystem } from '../api/hooks'
import type { ConnectionRow, ProviderView } from '../api/platform'
import { useConnections, useIdentity } from '../api/platform'
import { PageHeader } from '../layout/AppShell'
import { ServiceCard } from './system/ServiceCard'
import type { Health } from './system/ServiceCard'

/* Every service the platform runs on, what it is used for here, and whether it is healthy: one place where an
 * administrator sees the whole system. Logos name the product; credits are in /integrations/CREDITS.txt. */

const AIRFLOW_URL = import.meta.env.VITE_AIRFLOW_URL ?? 'http://localhost:8090'
const MINIO_URL = import.meta.env.VITE_MINIO_URL ?? 'http://localhost:9001'
const API_DOCS_URL = import.meta.env.VITE_API_DOCS_URL ?? 'http://localhost:8000/docs'
const LOGO = (name: string) => `/integrations/${name}.svg`
const ok = (healthy: boolean | undefined): Health => (healthy ? 'ok' : 'bad')

type Tab = 'services' | 'workers'

function Group({ title, hint, children }: { title: string; hint: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="text-sm font-medium text-ink">{title}</h2>
      <p className="mt-0.5 text-xs text-muted">{hint}</p>
      <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3">{children}</div>
    </section>
  )
}

const SOURCE_KIND: Record<string, { logo?: string; product: string }> = {
  SHAREPOINT: { logo: LOGO('microsoft'), product: 'Microsoft SharePoint' },
  GOOGLE_DRIVE: { logo: LOGO('googledrive'), product: 'Google Drive' },
  MCP_REMOTE: { logo: LOGO('modelcontextprotocol'), product: 'Any MCP server' },
  LOCAL_FOLDER: { product: 'Mounted network share' },
}

function sourceHealth(row: ConnectionRow): [Health, string] {
  if (!row.managed || row.enabled) return ['ok', 'Live']
  if (row.last_test?.ok) return ['info', 'Tested · off']
  if (row.last_test) return ['bad', 'Test failed']
  return ['warn', 'Needs a test']
}

function Services({ s, sources, providers }: { s: SystemStatus; sources: ConnectionRow[]; providers: ProviderView[] }) {
  const alive = s.engine.workers.filter((w) => w.alive).length
  return (
    <div className="space-y-8">
      <Group title="Core" hint="Where documents are stored, matched and searched.">
        <ServiceCard logo={LOGO('postgresql')} name="Database" product="PostgreSQL" health={ok(s.database.healthy)}
          usedFor="The system of record: properties, documents, matches, every decision and the job queue the engine works from."
          facts={[['Engine', s.database.dialect], ['Detail', s.database.detail ?? 'Connected']]} />
        <ServiceCard logo={LOGO('minio')} name="Document storage" product={s.storage?.kind === 's3' ? 'MinIO (S3 API)' : 'Local folder'}
          health={s.storage ? ok(s.storage.ok) : 'off'}
          usedFor="Every original file, stored once under its content hash; the console and website stream PDFs from here."
          facts={s.storage ? [['Location', s.storage.error ?? s.storage.location]] : []}
          href={s.storage?.kind === 's3' ? MINIO_URL : undefined} hrefLabel="Open MinIO console" />
        <ServiceCard logo={LOGO('opensearch')} name="Search" product={s.search.backend === 'OPENSEARCH' ? 'OpenSearch' : 'Database search'}
          health={s.search.backend === 'DB' ? 'ok' : s.search.healthy ? 'ok' : 'warn'}
          usedFor="Typo-tolerant property search on the website. If it is down, the website answers from the database instead."
          facts={[['Detail', s.search.detail]]} />
        <ServiceCard name="Resolver engine" product="PropDocs worker (Python)" health={s.engine.healthy ? 'ok' : 'bad'}
          usedFor="Reads each PDF, scores it against the buildings, files or queues it, and retrains the matcher."
          facts={[['Workers online', String(alive)], ['Jobs waiting', String(s.engine.queued_jobs)],
            ['Mode', s.engine.mode === 'WORKER' ? 'Dedicated workers' : 'Inside the API']]}
          href="/system?tab=workers" hrefLabel="See workers" />
        <ServiceCard logo={LOGO('fastapi')} name="API" product="FastAPI" health={ok(s.api.healthy)}
          usedFor="Serves the console and the website, records every decision, and hosts the read-only MCP server for AI tools."
          facts={[['Version', s.api.version], ['Checked', formatRelative(s.checked_at)]]} href={API_DOCS_URL} hrefLabel="API reference" />
        <ServiceCard logo={LOGO('airflow')} name="Scheduler" product={s.orchestrator?.scheduler === 'airflow' ? 'Apache Airflow' : 'Built into the engine'}
          health={s.orchestrator ? ok(s.orchestrator.healthy) : 'off'}
          usedFor="Runs the pipeline every 15 minutes and retraining weekly, retries failures, and stops when a quality check fails."
          facts={s.orchestrator ? [['Detail', s.orchestrator.detail]] : []}
          href={s.orchestrator?.scheduler === 'airflow' ? AIRFLOW_URL : undefined} hrefLabel="Open Airflow" />
      </Group>

      <Group title="Document sources" hint="Where documents come from. Every read goes through the connectors service and is logged.">
        <ServiceCard logo={LOGO('modelcontextprotocol')} name="Connectors service" product="MCP server (read-only)" health="ok"
          usedFor="The only part of the system that can reach your repositories. It lists and fetches files; it never writes."
          facts={[['Sources', String(sources.length)]]} href="/connectors?view=log" hrefLabel="Read log" />
        {sources.map((row) => {
          const kind = SOURCE_KIND[row.kind] ?? { product: row.kind_name }
          const [health, label] = sourceHealth(row)
          return (
            <ServiceCard key={row.name} logo={kind.logo} name={row.name} product={kind.product} health={health} statusLabel={label}
              usedFor={`${formatNumber(row.documents)} documents collected from here.`}
              facts={[['Location', row.config.site_url || row.config.folder_id || row.config.url || row.config.path || '—']]}
              href="/connectors" hrefLabel="Manage" />
          )
        })}
      </Group>

      <Group title="Sign-in" hint="Company accounts people use to open the console. Set up in Settings → Company sign-in.">
        {providers.map((p) => (
          <ServiceCard key={p.id} logo={LOGO(p.id === 'ENTRA' ? 'microsoft' : 'google')} name={`${p.id === 'ENTRA' ? 'Microsoft' : 'Google'} sign-in`}
            product={p.name} health={p.enabled ? 'ok' : 'off'} statusLabel={p.enabled ? 'On' : 'Not set up'}
            usedFor={p.enabled ? 'People sign in with their work account; an administrator gives each person a role.'
              : 'Not connected yet. Until it is, the sign-in page explains who can turn it on.'}
            facts={p.updated_by ? [['Last changed', `${p.updated_by}, ${p.updated_at ? formatRelative(p.updated_at) : ''}`]] : []}
            href="/settings?tab=sso" hrefLabel={p.enabled ? 'Settings' : 'Set up'} />
        ))}
      </Group>

      <Group title="Catalogue" hint="How the data is described for other teams.">
        <ServiceCard logo={LOGO('datahub')} name="Data catalogue" product="DataHub format" health="info" statusLabel="Published each run"
          usedFor="Every run publishes datasets, schemas, owners, a glossary and lineage that DataHub can ingest." />
      </Group>
    </div>
  )
}

function Workers({ s }: { s: SystemStatus }) {
  // Old containers leave heartbeats behind; show the live ones and those seen in the last hour.
  const recent = s.engine.workers.filter((w) => w.alive || w.last_seen_seconds < 3600)
  const hidden = s.engine.workers.length - recent.length
  return (
    <Card className="overflow-hidden">
      <table className="w-full text-sm">
        <thead className="border-b border-line bg-canvas/60 text-left text-xs text-muted">
          <tr>
            <th className="px-5 py-2.5 font-medium">Worker</th>
            <th className="px-3 py-2.5 font-medium">State</th>
            <th className="px-3 py-2.5 font-medium">Current job</th>
            <th className="px-3 py-2.5 text-right font-medium">Jobs done</th>
            <th className="px-5 py-2.5 text-right font-medium">Last heartbeat</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {recent.map((w) => (
            <tr key={w.worker_id}>
              <td className="px-5 py-2.5 font-mono text-xs">{w.worker_id}</td>
              <td className="px-3 py-2.5"><Badge tone={w.alive ? 'ok' : 'neutral'} dot>{w.alive ? (w.current_job_id ? 'Working' : 'Idle') : 'Offline'}</Badge></td>
              <td className="px-3 py-2.5 text-ink-2">{w.current_job_id ? `#${w.current_job_id}` : '—'}</td>
              <td className="px-3 py-2.5 text-right tabular">{w.jobs_completed}</td>
              <td className="px-5 py-2.5 text-right text-xs text-muted">{w.last_seen_seconds.toFixed(0)} s ago</td>
            </tr>
          ))}
        </tbody>
      </table>
      {hidden > 0 && <p className="border-t border-line px-5 py-2.5 text-xs text-muted">{hidden} older workers, offline for over an hour, are not shown.</p>}
    </Card>
  )
}

export function SystemPage() {
  const system = useSystem()
  const connections = useConnections()
  const identity = useIdentity()
  const [params, setParams] = useSearchParams()
  const tab: Tab = params.get('tab') === 'workers' ? 'workers' : 'services'
  const s = system.data
  return (
    <>
      <PageHeader title="Platform" description="Every service the platform runs on, what it does here, and whether it is healthy. Checked every 10 seconds." />
      <SegmentedControl<Tab> className="mb-5" value={tab} onChange={(t) => setParams(t === 'services' ? {} : { tab: t }, { replace: true })}
        options={[{ value: 'services', label: 'Services' }, { value: 'workers', label: 'Engine workers', count: s?.engine.workers.filter((w) => w.alive).length }]} />
      {system.isError ? (
        <ErrorState error={system.error} onRetry={() => system.refetch()} />
      ) : !s ? (
        <div className="grid gap-3 md:grid-cols-3">{[0, 1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-44" />)}</div>
      ) : tab === 'workers' ? <Workers s={s} /> : (
        <Services s={s} sources={connections.data ?? []} providers={identity.data?.providers ?? []} />
      )}
    </>
  )
}
