import { Cpu, Database, HardDrive, Search, Server, Workflow } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { formatRelative, titleCase } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card, CardHeader, DefinitionList } from '@propdocs/shared/ui/Card'
import { ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'

import { useSystem } from '../api/hooks'
import { PageHeader } from '../layout/AppShell'

function ServiceCard({ icon: Icon, name, healthy, warn = false, children }: {
  icon: LucideIcon; name: string; healthy: boolean; warn?: boolean; children: ReactNode
}) {
  return (
    <Card className="p-5">
      <div className="flex items-center gap-3">
        <span className="flex size-10 items-center justify-center rounded-lg bg-ink/5 text-ink-2"><Icon className="size-5" aria-hidden /></span>
        <p className="flex-1 font-medium text-ink">{name}</p>
        <Badge tone={!healthy ? 'bad' : warn ? 'warn' : 'ok'} dot>{!healthy ? 'Down' : warn ? 'Degraded' : 'Healthy'}</Badge>
      </div>
      <div className="mt-4">{children}</div>
    </Card>
  )
}

export function SystemPage() {
  const system = useSystem()
  const s = system.data
  return (
    <>
      <PageHeader title="System status" description="Each service runs in its own container. Checked every 10 seconds." />
      {system.isError ? (
        <ErrorState error={system.error} onRetry={() => system.refetch()} />
      ) : !s ? (
        <div className="grid gap-4 md:grid-cols-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-40" />)}</div>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            <ServiceCard icon={Server} name="API" healthy={s.api.healthy}>
              <DefinitionList items={[['Version', s.api.version], ['Checked', formatRelative(s.checked_at)]]} />
            </ServiceCard>
            <ServiceCard icon={Database} name="Database" healthy={s.database.healthy}>
              <DefinitionList items={[['Engine', titleCase(s.database.dialect)], ['Detail', s.database.detail ?? 'Connected']]} />
            </ServiceCard>
            <ServiceCard icon={Cpu} name="Resolver engine" healthy={s.engine.healthy}>
              <DefinitionList
                items={[
                  ['Mode', s.engine.mode === 'WORKER' ? 'Dedicated worker service' : 'Inline in API (local dev)'],
                  ['Workers online', String(s.engine.workers.filter((w) => w.alive).length)],
                  ['Queued jobs', String(s.engine.queued_jobs)],
                  ['Scheduled sync', s.engine.sync_interval_seconds ? `every ${Math.round(s.engine.sync_interval_seconds / 60)} min` : 'manual only'],
                ]}
              />
            </ServiceCard>
            <ServiceCard icon={Search} name="Search" healthy={s.search.backend === 'DB' || s.search.healthy} warn={s.search.backend === 'OPENSEARCH' && !s.search.healthy}>
              <DefinitionList items={[['Backend', titleCase(s.search.backend)], ['Detail', s.search.detail]]} />
            </ServiceCard>
            {s.storage && (
              <ServiceCard icon={HardDrive} name="Object storage" healthy={s.storage.ok}>
                <DefinitionList items={[['Backend', s.storage.kind === 's3' ? 'S3 (MinIO)' : titleCase(s.storage.kind)], ['Location', s.storage.error ?? s.storage.location]]} />
              </ServiceCard>
            )}
            {s.orchestrator && (
              <ServiceCard icon={Workflow} name="Orchestrator" healthy={s.orchestrator.healthy}>
                <DefinitionList items={[['Scheduler', s.orchestrator.scheduler === 'airflow' ? 'Apache Airflow' : 'Engine (built in)'], ['Detail', s.orchestrator.detail]]} />
              </ServiceCard>
            )}
          </div>
          {s.engine.workers.length > 0 && (
            <Card className="mt-4 overflow-hidden">
              <CardHeader title="Engine workers" description="Heartbeat every poll; a worker silent for 30 s is considered offline." />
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
                  {s.engine.workers.map((w) => (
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
            </Card>
          )}
        </>
      )}
    </>
  )
}
