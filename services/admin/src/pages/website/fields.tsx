import { ArrowDown, ArrowUp, Bold, ImageIcon, Italic, Link2, Plus, Trash2 } from 'lucide-react'
import { useId, useRef, useState } from 'react'

import { cx } from '@propdocs/shared/lib/format'
import { Input } from '@propdocs/shared/ui/Form'

import { useSiteLibrary } from '../../api/access'
import type { SiteField } from '../../api/platform'

export type Values = Record<string, unknown>
export const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'

/** What is wrong with one value, in the same words as the server; null when it is fine. */
export function fieldError(field: SiteField, value: unknown): string | null {
  if (field.kind === 'list') {
    const items = (value as Values[]) ?? []
    const low = field.min ?? 0
    const high = field.max_items ?? low
    if (items.length < low || items.length > high) return low === high ? `needs exactly ${low} items` : `needs ${low} to ${high} items`
    return null
  }
  const text = String(value ?? '').trim()
  if (!text) return field.optional ? null : 'cannot be empty'
  if (text.length > field.max) return `at most ${field.max} characters`
  if (field.kind === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(text)) return 'not a valid email address'
  if (field.kind === 'phone' && !/^[+()\d][\d\s().-]{6,24}$/.test(text)) return 'not a valid phone number'
  if (field.kind === 'url' && !/^(https:\/\/|\/)\S*$/.test(text)) return 'must start with https:// or /'
  return null
}

/** Every problem in a section, as "Field: problem" lines (lists report their items too). */
export function sectionErrors(fields: SiteField[], value: Values, prefix = ''): string[] {
  const out: string[] = []
  for (const field of fields) {
    const label = `${prefix}${field.label}`
    const problem = fieldError(field, value[field.key])
    if (problem) out.push(`${label}: ${problem}`)
    if (field.kind === 'list') {
      ;((value[field.key] as Values[]) ?? []).forEach((item, i) =>
        out.push(...sectionErrors(field.item_fields ?? [], item ?? {}, `${label} ${i + 1} → `)),
      )
    }
  }
  return out
}

function Counter({ value, max }: { value: string; max: number }) {
  const near = value.length > max * 0.9
  return <span className={cx('text-[11px] tabular', value.length > max ? 'text-bad' : near ? 'text-warn' : 'text-subtle')}>{value.length}/{max}</span>
}

function Label({ id, field, value }: { id: string; field: SiteField; value: string }) {
  return (
    <span className="flex items-center justify-between gap-2">
      <label htmlFor={id} className="text-xs font-medium text-ink-2">
        {field.label}
        {field.optional && <span className="ml-1 font-normal text-subtle">(optional)</span>}
      </label>
      {field.kind !== 'image' && <Counter value={value} max={field.max} />}
    </span>
  )
}

const AREA = 'mt-1 w-full resize-y rounded-lg bg-surface px-3 py-2 text-sm text-ink shadow-card-strong outline-none ring-inset focus:ring-2 focus:ring-primary'

function RichField({ id, value, onChange }: { id: string; value: string; onChange: (v: string) => void }) {
  const ref = useRef<HTMLTextAreaElement>(null)
  const wrap = (before: string, after: string, fallback: string) => {
    const el = ref.current
    if (!el) return
    const { selectionStart: a, selectionEnd: b } = el
    const chosen = value.slice(a, b) || fallback
    onChange(value.slice(0, a) + before + chosen + after + value.slice(b))
    requestAnimationFrame(() => {
      el.focus()
      el.setSelectionRange(a + before.length, a + before.length + chosen.length)
    })
  }
  const tool = 'rounded-md p-1.5 text-muted hover:bg-hover hover:text-ink'
  return (
    <div className="mt-1 overflow-hidden rounded-lg shadow-card-strong focus-within:ring-2 focus-within:ring-primary">
      <div className="flex items-center gap-0.5 border-b border-line bg-canvas px-1.5 py-1">
        <button type="button" className={tool} title="Bold" aria-label="Bold" onClick={() => wrap('**', '**', 'bold text')}><Bold className="size-3.5" /></button>
        <button type="button" className={tool} title="Italic" aria-label="Italic" onClick={() => wrap('*', '*', 'italic text')}><Italic className="size-3.5" /></button>
        <button type="button" className={tool} title="Link" aria-label="Link" onClick={() => wrap('[', '](/contact)', 'link text')}><Link2 className="size-3.5" /></button>
        <span className="ml-auto pr-1 text-[11px] text-subtle">Empty line = new paragraph</span>
      </div>
      <textarea id={id} ref={ref} value={value} rows={7} onChange={(e) => onChange(e.target.value)} className="block w-full resize-y bg-surface px-3 py-2 text-sm leading-6 text-ink outline-none" />
    </div>
  )
}

function ImageField({ id, value, onChange }: { id: string; value: string; onChange: (v: string) => void }) {
  const library = useSiteLibrary()
  const [open, setOpen] = useState(false)
  const current = library.data?.photos.find((p) => p.src === value)
  return (
    <div className="mt-1">
      <button id={id} type="button" onClick={() => setOpen((v) => !v)} className="flex w-full items-center gap-3 rounded-lg bg-surface p-2 text-left shadow-card-strong hover:bg-hover">
        {value ? <img src={`${WEBSITE_URL}${value}`} alt="" className="h-12 w-20 rounded-md object-cover" /> : <span className="flex h-12 w-20 items-center justify-center rounded-md bg-canvas"><ImageIcon className="size-4 text-subtle" /></span>}
        <span className="min-w-0 flex-1 text-sm">
          <span className="block truncate text-ink">{current?.label ?? 'Choose a photo'}</span>
          <span className="text-xs text-primary">{open ? 'Close library' : 'Change photo'}</span>
        </span>
      </button>
      {open && (
        <div className="mt-2 grid grid-cols-3 gap-2 rounded-lg bg-canvas p-2 shadow-card">
          {library.data?.photos.map((photo) => (
            <button
              key={photo.src}
              type="button"
              title={photo.label}
              onClick={() => {
                onChange(photo.src)
                setOpen(false)
              }}
              className={cx('overflow-hidden rounded-md ring-offset-1 transition hover:ring-2 hover:ring-primary/50', photo.src === value && 'ring-2 ring-primary')}
            >
              <img src={`${WEBSITE_URL}${photo.src}`} alt={photo.label} loading="lazy" className="aspect-[4/3] w-full object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

/** One field of any kind except lists. */
export function FieldInput({ field, value, onChange }: { field: SiteField; value: string; onChange: (v: string) => void }) {
  const id = useId()
  const problem = fieldError(field, value)
  return (
    <div>
      <Label id={id} field={field} value={value} />
      {field.kind === 'textarea' ? (
        <textarea id={id} value={value} rows={3} onChange={(e) => onChange(e.target.value)} className={AREA} />
      ) : field.kind === 'rich' ? (
        <RichField id={id} value={value} onChange={onChange} />
      ) : field.kind === 'image' ? (
        <ImageField id={id} value={value} onChange={onChange} />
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
      {problem ? <p className="mt-1 text-[11px] text-bad">{problem}</p> : field.help && <p className="mt-1 text-[11px] text-subtle">{field.help}</p>}
    </div>
  )
}

/** A list of items: edit each, move it up or down, remove it, or add one, within the design's limits. */
export function ListField({ field, items, onChange }: { field: SiteField; items: Values[]; onChange: (next: Values[]) => void }) {
  const low = field.min ?? 0
  const high = field.max_items ?? low
  const move = (from: number, to: number) => {
    const next = [...items]
    const [item] = next.splice(from, 1)
    next.splice(to, 0, item)
    onChange(next)
  }
  const blank = () => Object.fromEntries((field.item_fields ?? []).map((f) => [f.key, '']))
  const btn = 'rounded-md p-1 text-subtle hover:bg-surface hover:text-ink disabled:opacity-30 disabled:hover:bg-transparent'
  return (
    <div className="space-y-3">
      <p className="flex items-center justify-between text-xs font-medium text-ink-2">
        {field.label}
        <span className="font-normal text-subtle">{low === high ? `${low} items` : `${items.length} of up to ${high}`}</span>
      </p>
      {items.map((item, i) => (
        <div key={i} className="space-y-3 rounded-lg bg-canvas p-3 shadow-card">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-medium tracking-wide text-subtle uppercase">Item {i + 1}</p>
            <div className="flex gap-0.5">
              <button type="button" className={btn} disabled={i === 0} onClick={() => move(i, i - 1)} aria-label={`Move item ${i + 1} up`}><ArrowUp className="size-3.5" /></button>
              <button type="button" className={btn} disabled={i === items.length - 1} onClick={() => move(i, i + 1)} aria-label={`Move item ${i + 1} down`}><ArrowDown className="size-3.5" /></button>
              {low !== high && (
                <button type="button" className={btn} disabled={items.length <= low} onClick={() => onChange(items.filter((_, j) => j !== i))} aria-label={`Remove item ${i + 1}`}><Trash2 className="size-3.5" /></button>
              )}
            </div>
          </div>
          {field.item_fields?.map((sub) => (
            <FieldInput
              key={sub.key}
              field={sub}
              value={String(item[sub.key] ?? '')}
              onChange={(v) => onChange(items.map((it, j) => (j === i ? { ...it, [sub.key]: v } : it)))}
            />
          ))}
        </div>
      ))}
      {low !== high && items.length < high && (
        <button type="button" onClick={() => onChange([...items, blank()])} className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-dashed border-line-strong py-2 text-sm font-medium text-primary hover:bg-primary-soft">
          <Plus className="size-4" /> Add {field.label.toLowerCase().replace(/s$/, '')}
        </button>
      )}
    </div>
  )
}
