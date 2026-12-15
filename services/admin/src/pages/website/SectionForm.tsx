import { ChevronDown, CircleAlert } from 'lucide-react'

import { cx } from '@propdocs/shared/lib/format'

import type { SiteField } from '../../api/platform'
import type { Values } from './fields'
import { FieldInput, ListField, sectionErrors } from './fields'

export interface SectionDef {
  id: string
  label: string
  fields: SiteField[]
}

/** One fixed section of a page: a header that opens it, and its fields. Opened by the editor or by a click on
 * the matching part of the live preview. */
export function SectionForm({
  section, value, onChange, open, onToggle, changed,
}: {
  section: SectionDef
  value: Values
  onChange: (next: Values) => void
  open: boolean
  onToggle: () => void
  changed: boolean
}) {
  const problems = sectionErrors(section.fields, value).length
  return (
    <section id={`section-${section.id}`} className={cx('scroll-mt-4 rounded-xl bg-surface shadow-card transition', open && 'ring-2 ring-primary/30')}>
      <button type="button" onClick={onToggle} aria-expanded={open} className="flex w-full items-center gap-2 px-4 py-3 text-left">
        <span className="flex-1 text-sm font-medium text-ink">{section.label}</span>
        {problems > 0 && (
          <span className="flex items-center gap-1 text-[11px] font-medium text-bad">
            <CircleAlert className="size-3.5" aria-hidden /> {problems} to fix
          </span>
        )}
        {changed && problems === 0 && <span className="size-2 rounded-full bg-warn" title="Changed, not published" />}
        <ChevronDown className={cx('size-4 text-subtle transition', open && 'rotate-180')} aria-hidden />
      </button>
      {open && (
        <div className="space-y-4 border-t border-line px-4 py-4">
          {section.fields.map((field) =>
            field.kind === 'list' ? (
              <ListField
                key={field.key}
                field={field}
                items={(value[field.key] as Values[]) ?? []}
                onChange={(items) => onChange({ ...value, [field.key]: items })}
              />
            ) : (
              <FieldInput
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
