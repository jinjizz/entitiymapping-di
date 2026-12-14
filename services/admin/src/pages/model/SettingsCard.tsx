import { useEffect, useMemo, useState } from 'react'

import { Button } from '@propdocs/shared/ui/Button'
import { Card, CardBody, CardHeader, DefinitionList } from '@propdocs/shared/ui/Card'
import { Skeleton } from '@propdocs/shared/ui/Feedback'
import { Input } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { type Tunable, useRuntimeSettings, useSaveRuntimeSettings } from '../../api/matching'

function Field({ tunable, value, onChange, onReset }: {
  tunable: Tunable; value: string; onChange: (v: string) => void; onReset: () => void
}) {
  return (
    <div className="grid gap-1.5 py-3 sm:grid-cols-[1fr_8rem] sm:items-start sm:gap-4">
      <div>
        <label htmlFor={tunable.key} className="text-sm font-medium text-ink">{tunable.label}</label>
        <p className="text-xs leading-relaxed text-muted">{tunable.help}</p>
        {tunable.overridden && (
          <button type="button" onClick={onReset} className="mt-1 text-xs text-primary hover:underline">
            Reset to default ({tunable.default})
          </button>
        )}
      </div>
      <Input
        id={tunable.key}
        type="number"
        inputMode="decimal"
        min={tunable.minimum}
        max={tunable.maximum}
        step={tunable.step}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="tabular"
      />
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
    if (settings.data) setDraft(Object.fromEntries(settings.data.editable.map((t) => [t.key, String(t.value)])))
  }, [settings.data])

  const groups = useMemo(() => {
    const out = new Map<string, Tunable[]>()
    settings.data?.editable.forEach((t) => out.set(t.group, [...(out.get(t.group) ?? []), t]))
    return [...out.entries()]
  }, [settings.data])

  const changed = settings.data?.editable.filter((t) => draft[t.key] !== undefined && Number(draft[t.key]) !== t.value) ?? []
  const submit = (values: Record<string, number | null>) =>
    save.mutate(values, {
      onSuccess: () => toast.push('ok', 'Settings saved', 'They apply from the next pipeline run. No restart needed.'),
      onError: (error) => toast.push('bad', 'Not saved', error.message),
    })

  return (
    <Card>
      <CardHeader
        title="How matching behaves"
        description="Change these here; every change is recorded in Settings → Change log."
        actions={
          <Button size="sm" variant="primary" disabled={!changed.length || save.isPending} onClick={() => submit(Object.fromEntries(changed.map((t) => [t.key, Number(draft[t.key])])))}>
            Save {changed.length ? `(${changed.length})` : ''}
          </Button>
        }
      />
      <CardBody>
        {!settings.data ? (
          <Skeleton className="h-64" />
        ) : (
          <>
            {groups.map(([group, items]) => (
              <section key={group} className="mb-2">
                <h4 className="eyebrow mt-2 text-muted">{group}</h4>
                <div className="divide-y divide-line">
                  {items.map((t) => (
                    <Field key={t.key} tunable={t} value={draft[t.key] ?? ''} onChange={(v) => setDraft((d) => ({ ...d, [t.key]: v }))} onReset={() => submit({ [t.key]: null })} />
                  ))}
                </div>
              </section>
            ))}
            <h4 className="eyebrow mt-4 mb-2 text-muted">Set by your platform team</h4>
            <DefinitionList items={settings.data.readonly.map((r) => [r.label, <span key={r.key} className="font-mono text-xs break-all">{r.value}</span>])} />
          </>
        )}
      </CardBody>
    </Card>
  )
}
