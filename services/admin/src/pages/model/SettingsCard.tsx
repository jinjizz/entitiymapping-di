import { ChevronDown } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { Button } from '@propdocs/shared/ui/Button'
import { Card, CardBody, CardHeader } from '@propdocs/shared/ui/Card'
import { Skeleton } from '@propdocs/shared/ui/Feedback'
import { Input } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { type Tunable, useRuntimeSettings, useSaveRuntimeSettings } from '../../api/matching'

/* Numbers as people think of them: 85 % rather than 0.85, 15 minutes rather than 900. Stored values stay as they are. */
const SCALE: Record<string, number> = { percent: 100, minutes: 1 / 60 }
// "minutes" are stored in seconds; "minutes_idle" are stored as the minutes people see.
const UNIT_LABEL: Record<string, string> = { percent: '%', minutes_idle: 'minutes' }
const scaleOf = (t: Tunable) => SCALE[t.unit] ?? 1
const toShown = (t: Tunable, stored: number) => String(Number((stored * scaleOf(t)).toFixed(4)))
const toStored = (t: Tunable, shown: string) => Number((Number(shown) / scaleOf(t)).toFixed(6))
const unitLabel = (t: Tunable) => UNIT_LABEL[t.unit] ?? t.unit

function Field({ tunable, value, onChange, onReset }: {
  tunable: Tunable; value: string; onChange: (v: string) => void; onReset: () => void
}) {
  return (
    <div className="grid gap-2 py-4 sm:grid-cols-[1fr_12rem] sm:items-start sm:gap-6">
      <div>
        <label htmlFor={tunable.key} className="text-sm font-medium text-ink">{tunable.label}</label>
        <p className="mt-0.5 text-sm leading-5 text-muted">{tunable.help}</p>
        {tunable.overridden && (
          <button type="button" onClick={onReset} className="mt-1 cursor-pointer text-[13px] font-medium text-primary hover:underline">
            Back to {toShown(tunable, tunable.default)} {unitLabel(tunable)}
          </button>
        )}
      </div>
      <div className="flex items-center gap-2">
      <Input
        id={tunable.key}
        type="number"
        inputMode="decimal"
        min={toShown(tunable, tunable.minimum)}
        max={toShown(tunable, tunable.maximum)}
        step={toShown(tunable, tunable.step)}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="text-right tabular"
      />
      <span className="w-14 shrink-0 text-sm text-muted">{unitLabel(tunable)}</span>
      </div>
    </div>
  )
}

/** Behaviour an administrator may change live. Infrastructure is shown, never edited, here. */
export function SettingsCard() {
  const settings = useRuntimeSettings()
  const save = useSaveRuntimeSettings()
  const toast = useToast()
  const [draft, setDraft] = useState<Record<string, string>>({})

  useEffect(() => {
    if (settings.data) setDraft(Object.fromEntries(settings.data.editable.map((t) => [t.key, toShown(t, t.value)])))
  }, [settings.data])

  const groups = useMemo(() => {
    const out = new Map<string, Tunable[]>()
    settings.data?.editable.forEach((t) => out.set(t.group, [...(out.get(t.group) ?? []), t]))
    return [...out.entries()]
  }, [settings.data])

  const changed = settings.data?.editable.filter((t) => draft[t.key] !== undefined && draft[t.key].trim() !== '' && toStored(t, draft[t.key]) !== t.value) ?? []
  const submit = (values: Record<string, number | null>) =>
    save.mutate(values, {
      onSuccess: () => toast.push('ok', 'Settings saved', 'They apply from the next run.'),
      onError: (error) => toast.push('bad', 'Not saved', error.message),
    })

  const section = (group: string, items: Tunable[], titled: boolean) => (
    <section key={group} className="mb-2">
      {titled && <h4 className="mt-6 text-sm font-medium text-ink">{group}</h4>}
      <div className="divide-y divide-line">
        {items.map((t) => (
          <Field key={t.key} tunable={t} value={draft[t.key] ?? ''} onChange={(v) => setDraft((d) => ({ ...d, [t.key]: v }))} onReset={() => submit({ [t.key]: null })} />
        ))}
      </div>
    </section>
  )

  return (
    <Card>
      <CardHeader
        title="Settings"
        description="They apply from the next run. Every change is recorded."
        actions={
          <Button size="sm" variant="primary" disabled={!changed.length || save.isPending} onClick={() => submit(Object.fromEntries(changed.map((t) => [t.key, toStored(t, draft[t.key])])))}>
            Save {changed.length ? `(${changed.length})` : ''}
          </Button>
        }
      />
      <CardBody>
        {!settings.data ? (
          <Skeleton className="h-64" />
        ) : (
          <>
            {/* The first group is what people come here for; the rest rarely needs touching. */}
            {groups.slice(0, 1).map(([group, items]) => section(group, items, false))}
            <details className="group mt-2 border-t border-line pt-4">
              <summary className="flex cursor-pointer list-none items-center gap-1.5 text-sm font-medium text-primary">
                <ChevronDown className="size-4 transition-transform group-open:rotate-180" aria-hidden /> More settings
              </summary>
            {groups.slice(1).map(([group, items]) => section(group, items, true))}
              <p className="mt-4 text-sm text-muted">
                Schedules, storage and other connections are under <Link to="/settings?tab=config" className="font-medium text-primary hover:underline">Settings, Configuration</Link>. Administrators can change them.
              </p>
            </details>
          </>
        )}
      </CardBody>
    </Card>
  )
}
