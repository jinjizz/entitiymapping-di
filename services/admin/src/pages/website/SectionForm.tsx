import { ChevronDown } from 'lucide-react'
import { useId, useState } from 'react'

import { cx } from '@propdocs/shared/lib/format'
import { Input } from '@propdocs/shared/ui/Form'

import type { SiteField } from '../../api/platform'

type Values = Record<string, unknown>

function Counter({ value, max }: { value: string; max: number }) {
  const near = value.length > max * 0.9
  return <span className={cx('text-[11px] tabular', value.length > max ? 'text-bad' : near ? 'text-warn' : 'text-subtle')}>{value.length}/{max}</span>
}

function TextField({ field, value, onChange }: { field: SiteField; value: string; onChange: (v: string) => void }) {
  const id = useId()
  return (
    <label htmlFor={id} className="block">
      <span className="flex items-center justify-between">
        <span className="text-xs font-medium text-ink-2">{field.label}</span>
        <Counter value={value} max={field.max} />
      </span>
      {field.kind === 'textarea' ? (
        <textarea
          id={id}
          value={value}
          rows={3}
          onChange={(e) => onChange(e.target.value)}
          className="mt-1 w-full resize-y rounded-lg bg-surface px-3 py-2 text-sm text-ink shadow-card-strong outline-none ring-inset focus:ring-2 focus:ring-primary"
        />
      ) : (
        <Input
          id={id}
          className="mt-1"
          value={value}
          type={field.kind === 'email' ? 'email' : field.kind === 'phone' ? 'tel' : 'text'}
          inputMode={field.kind === 'phone' ? 'tel' : undefined}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </label>
  )
}

export function SectionForm({
  section, value, onChange,
}: { section: { id: string; label: string; fields: SiteField[] }; value: Values; onChange: (next: Values) => void }) {
  const [open, setOpen] = useState(true)
  return (
    <section className="rounded-xl shadow-card">
      <button type="button" onClick={() => setOpen((v) => !v)} className="flex w-full items-center justify-between px-4 py-3 text-left">
        <span className="text-sm font-medium text-ink">{section.label}</span>
        <ChevronDown className={cx('size-4 text-subtle transition', open && 'rotate-180')} />
      </button>
      {open && (
        <div className="space-y-4 border-t border-line px-4 py-4">
          {section.fields.map((field) =>
            field.kind === 'list' ? (
              <div key={field.key} className="space-y-3">
                <p className="text-xs font-medium text-ink-2">{field.label}</p>
                {((value[field.key] as Values[]) ?? []).map((item, i) => (
                  <div key={i} className="space-y-3 rounded-lg bg-canvas p-3 shadow-card">
                    <p className="text-[11px] font-medium tracking-wide text-subtle uppercase">Item {i + 1}</p>
                    {field.item_fields?.map((sub) => (
                      <TextField
                        key={sub.key}
                        field={sub}
                        value={String(item[sub.key] ?? '')}
                        onChange={(v) => {
                          const list = [...((value[field.key] as Values[]) ?? [])]
                          list[i] = { ...list[i], [sub.key]: v }
                          onChange({ ...value, [field.key]: list })
                        }}
                      />
                    ))}
                  </div>
                ))}
              </div>
            ) : (
              <TextField
                key={field.key}
                field={field}
                value={String(value[field.key] ?? '')}
                onChange={(v) => onChange({ ...value, [field.key]: v })}
              />
            ),
          )}
        </div>
      )}
    </section>
  )
}
