import { Building2, ChevronDown, FlaskConical, KeyRound, ScanText, ShieldCheck, Sparkles } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import { cx, formatRelative } from '@propdocs/shared/lib/format'
import { Button } from '@propdocs/shared/ui/Button'
import { Card, CardHeader } from '@propdocs/shared/ui/Card'
import { ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { Input, Select } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { Changes, Group, GroupKey, Variable } from '../../api/environment'
import { useEnvironment, useSaveGroup, useTestGroup } from '../../api/environment'
import type { TestResult } from '../../api/platform'
import { CheckList, CopyField } from '../../components/platform/ConfigForm'

const MARK: Record<GroupKey, string | LucideIcon> = {
  general: Building2, schedule: '/integrations/airflow.svg', storage: '/integrations/minio.svg', scans: ScanText,
  search: '/integrations/opensearch.svg', catalogue: '/integrations/datahub.svg', security: ShieldCheck, demo: KeyRound,
}

/* Fields that mean nothing until another one says so. */
const ONLY_WHEN: Record<string, (value: (key: string) => string) => boolean> = {
  AIRFLOW_URL: (v) => v('SCHEDULER') === 'airflow',
  AIRFLOW_PUBLIC_URL: (v) => v('SCHEDULER') === 'airflow',
  AIRFLOW_USER: (v) => v('SCHEDULER') === 'airflow',
  AIRFLOW_PASSWORD: (v) => v('SCHEDULER') === 'airflow',
  S3_ENDPOINT: (v) => v('OBJECT_STORE') === 's3',
  S3_BUCKET: (v) => v('OBJECT_STORE') === 's3',
  S3_REGION: (v) => v('OBJECT_STORE') === 's3',
  S3_ACCESS_KEY: (v) => v('OBJECT_STORE') === 's3',
  S3_SECRET_KEY: (v) => v('OBJECT_STORE') === 's3',
  S3_SECURE: (v) => v('OBJECT_STORE') === 's3',
  STORAGE_CONSOLE_URL: (v) => v('OBJECT_STORE') === 's3',
  OCR_LANGUAGES: (v) => v('OCR_ENABLED') === 'true',
}

const chosen = (group: Group, key: string) => {
  const variable = group.variables.find((v) => v.key === key)
  return variable?.choices.find((c) => c.value === variable.value)?.label ?? variable?.value ?? ''
}
const valueOf = (group: Group, key: string) => group.variables.find((v) => v.key === key)?.value ?? ''

/** How the group is set right now, in a few words, so most questions need no click. */
function summary(group: Group): string {
  switch (group.key) {
    case 'general': return valueOf(group, 'ORGANISATION')
    case 'schedule': return `${chosen(group, 'SYNC_INTERVAL_SECONDS')} · ${chosen(group, 'SCHEDULER')}`
    case 'storage': return valueOf(group, 'OBJECT_STORE') === 's3' ? `${valueOf(group, 'S3_ENDPOINT')}, bucket ${valueOf(group, 'S3_BUCKET')}` : chosen(group, 'OBJECT_STORE')
    case 'scans': return valueOf(group, 'OCR_ENABLED') === 'true' ? `On · ${valueOf(group, 'OCR_LANGUAGES').split('+').join(', ')}` : 'Off'
    case 'search': return valueOf(group, 'SEARCH_SERVICE_URL') || 'In the database'
    case 'catalogue': return valueOf(group, 'DATAHUB_GMS_URL') || 'Not connected'
    case 'security': return chosen(group, 'SECOND_FACTOR')
    case 'demo': return valueOf(group, 'DEMO_LOGIN') === 'true' ? 'On' : 'Off'
  }
}

/** Long, random, and readable in a terminal. */
function strongPassword(): string {
  const letters = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
  // 224 is the largest multiple of 56 under 256: dropping the rest keeps every letter equally likely.
  const usable: number[] = []
  while (usable.length < 24) usable.push(...[...crypto.getRandomValues(new Uint8Array(32))].filter((n) => n < 224))
  return usable.slice(0, 24).map((n) => letters[n % letters.length]).join('')
}

function Switch({ id, on, onChange }: { id: string; on: boolean; onChange: (on: boolean) => void }) {
  return (
    <button id={id} type="button" role="switch" aria-checked={on} onClick={() => onChange(!on)}
      className={cx('relative h-6 w-11 shrink-0 cursor-pointer rounded-full transition-colors', on ? 'bg-primary' : 'bg-line-strong')}>
      <span className={cx('absolute top-0.5 left-0.5 size-5 rounded-full bg-surface shadow-sm transition-transform', on && 'translate-x-5')} />
    </button>
  )
}

function Field({ variable: v, value, onChange, generated, onGenerate }: {
  variable: Variable; value: string | undefined; onChange: (value: string) => void; generated: boolean; onGenerate: () => void
}) {
  const id = `env-${v.key}`
  const shown = value ?? v.value
  const picked = v.kind === 'languages' ? shown.split('+').filter(Boolean) : []
  return (
    <div className="grid gap-2 py-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] sm:gap-6">
      <div>
        <label htmlFor={id} className="text-sm font-medium text-ink">{v.label}{v.optional && v.kind !== 'secret' && <span className="ml-1.5 font-normal text-muted">optional</span>}</label>
        {v.help && <p className="mt-0.5 text-[13px] leading-5 text-muted">{v.help}</p>}
      </div>
      <div className="min-w-0">
        {v.kind === 'choice' ? (
          <Select id={id} value={shown} onChange={(e) => onChange(e.target.value)}>
            {v.choices.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </Select>
        ) : v.kind === 'switch' ? (
          <Switch id={id} on={shown === 'true'} onChange={(on) => onChange(String(on))} />
        ) : v.kind === 'languages' ? (
          <div id={id} role="group" aria-label={v.label} className="flex flex-wrap gap-1.5">
            {v.choices.map((c) => (
              <button key={c.value} type="button" aria-pressed={picked.includes(c.value)}
                onClick={() => onChange((picked.includes(c.value) ? picked.filter((x) => x !== c.value) : [...picked, c.value]).join('+'))}
                className={cx('h-8 cursor-pointer rounded-full px-3 font-mono text-[13px] ring-1 ring-inset', picked.includes(c.value) ? 'bg-ink text-white ring-ink' : 'bg-surface text-ink-2 ring-line-strong hover:bg-hover')}>
                {c.label}
              </button>
            ))}
          </div>
        ) : v.kind === 'secret' ? (
          <>
            {generated && value ? <CopyField label="New password. Copy it now; it is not shown again." value={value} /> : (
              <Input id={id} type="password" autoComplete="new-password" value={value ?? ''} onChange={(e) => onChange(e.target.value)}
                placeholder={!v.readable ? 'Enter it again' : v.hint ? 'Stored. Type a new one to change it.' : 'Not set'} />
            )}
            {v.key === 'AIRFLOW_PASSWORD' && (
              <button type="button" onClick={onGenerate} className="mt-1.5 inline-flex cursor-pointer items-center gap-1.5 text-[13px] font-medium text-primary hover:underline">
                <Sparkles className="size-3.5" aria-hidden /> {generated && value ? 'Make another' : 'Make one for me'}
              </button>
            )}
            {!v.readable && <p className="mt-1 text-[13px] text-bad">It was stored with another encryption key and cannot be read.</p>}
          </>
        ) : (
          <Input id={id} type="text" inputMode={v.kind === 'url' ? 'url' : undefined} autoComplete="off" spellCheck={false} value={shown} placeholder={v.placeholder} onChange={(e) => onChange(e.target.value)} />
        )}
      </div>
    </div>
  )
}

function GroupCard({ group, open, onToggle }: { group: Group; open: boolean; onToggle: () => void }) {
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [generated, setGenerated] = useState(false)
  const [result, setResult] = useState<TestResult | null>(null)
  const save = useSaveGroup()
  const test = useTestGroup()
  const toast = useToast()
  const Mark = MARK[group.key]

  const now = (key: string) => draft[key] ?? valueOf(group, key)
  const visible = group.variables.filter((v) => ONLY_WHEN[v.key]?.(now) ?? true)
  // Only what differs is sent. An empty secret field means "keep the stored one".
  const changes: Changes = Object.fromEntries(visible
    .filter((v) => draft[v.key] !== undefined && (v.kind === 'secret' ? draft[v.key] !== '' : draft[v.key] !== v.value))
    .map((v) => [v.key, draft[v.key]]))
  const dirty = Object.keys(changes).length > 0
  const ownHere = group.variables.filter((v) => v.changed_here)
  const reset = () => { setDraft({}); setGenerated(false) }

  const submit = (values: Changes, force = false) => save.mutate({ group: group.key, values, force }, {
    onSuccess: (r) => {
      setResult(r.test)
      if (!r.saved) return
      reset()
      toast.push('ok', `${group.title} saved`, 'It applies everywhere within a few seconds. No restart needed.')
    },
    onError: (e) => { setResult(null); toast.push('bad', 'Not saved', e.message) },
  })

  return (
    <Card>
      <button type="button" onClick={onToggle} aria-expanded={open} className="flex w-full cursor-pointer items-center gap-3.5 px-4 py-4 text-left sm:px-5">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-surface shadow-tile">
          {typeof Mark === 'string' ? <img src={Mark} alt="" className="size-6 object-contain" /> : <Mark className="size-5 text-ink-2" aria-hidden />}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[15px] font-medium text-ink">{group.title}</span>
          <span className="block truncate text-sm text-muted">{summary(group)}</span>
        </span>
        <ChevronDown className={cx('size-5 shrink-0 text-subtle transition-transform', open && 'rotate-180')} aria-hidden />
      </button>
      {open && (
        <form className="border-t border-line px-4 pb-5 sm:px-5" onSubmit={(e) => { e.preventDefault(); if (dirty) submit(changes) }}>
          <p className="pt-4 text-sm text-muted">{group.help}</p>
          <div className="divide-y divide-line">
            {visible.map((v) => (
              <Field key={v.key} variable={v} value={draft[v.key]} generated={generated}
                onChange={(value) => { setDraft((d) => ({ ...d, [v.key]: value })); setResult(null) }}
                onGenerate={() => { setDraft((d) => ({ ...d, [v.key]: strongPassword() })); setGenerated(true); setResult(null) }} />
            ))}
          </div>
          {result && <CheckList result={result} className="mt-2 mb-4" />}
          {result && !result.ok && dirty && (
            <p className="mb-4 text-sm text-ink-2">
              Nothing was saved; the old setup keeps working.{' '}
              <button type="button" className="cursor-pointer font-medium text-primary hover:underline" onClick={() => submit(changes, true)}>Save it anyway</button>
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
            <Button type="submit" variant="primary" disabled={!dirty} loading={save.isPending}>{group.testable ? 'Test and save' : 'Save'}</Button>
            {group.testable && (
              <Button icon={<FlaskConical className="size-4" />} loading={test.isPending}
                onClick={() => test.mutate({ group: group.key, values: changes }, { onSuccess: setResult, onError: (e) => toast.push('bad', 'Could not test', e.message) })}>
                Test
              </Button>
            )}
            {dirty && <Button variant="ghost" onClick={() => { reset(); setResult(null) }}>Cancel</Button>}
            {!dirty && ownHere.length > 0 && (
              <Button variant="ghost" className="sm:ml-auto" onClick={() => submit(Object.fromEntries(ownHere.map((v) => [v.key, null])))}>Back to the installed values</Button>
            )}
          </div>
        </form>
      )}
    </Card>
  )
}

/** Everything that used to need an edit of a file on the server, in one place, tested before it is saved. */
export function ConfigurationTab() {
  const environment = useEnvironment()
  const [params, setParams] = useSearchParams()
  const open = params.get('open')
  const e = environment.data
  if (environment.isError) return <ErrorState error={environment.error} onRetry={() => environment.refetch()} />
  if (!e) return <div className="space-y-3">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[74px] rounded-2xl" />)}</div>
  return (
    <div className="space-y-3">
      {e.groups.map((g) => (
        <GroupCard key={g.key} group={g} open={open === g.key}
          onToggle={() => setParams(open === g.key ? { tab: 'config' } : { tab: 'config', open: g.key }, { replace: true })} />
      ))}
      <Card className="mt-6">
        <CardHeader title="Set on the server" description="PropDocs needs these before it can open this page, so they stay in the .env file." />
        <ul className="divide-y divide-line">
          {e.fixed.map((f) => (
            <li key={f.key} className="grid gap-x-6 gap-y-1 px-4 py-3 text-sm sm:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] sm:px-5">
              <span><span className="block font-medium text-ink">{f.label}</span><span className="block text-[13px] leading-5 text-muted">{f.why}</span></span>
              <span className="min-w-0"><span className="block break-words text-ink-2">{f.value}</span><code className="font-mono text-xs text-muted">{f.key}</code></span>
            </li>
          ))}
        </ul>
      </Card>
      {e.updated_by && e.updated_at && <p className="px-1 text-[13px] text-muted">Last changed by {e.updated_by}, {formatRelative(e.updated_at)}. Every change is listed under History.</p>}
    </div>
  )
}
