import { CircleAlert, Send, X } from 'lucide-react'

import { Button } from '@propdocs/shared/ui/Button'

import type { SiteField, SitePage } from '../../api/platform'
import type { Values } from './fields'
import { sectionErrors } from './fields'

export interface Change {
  where: string
  was: string
  now: string
}

function flatten(fields: SiteField[], value: Values, prefix: string, out: Map<string, string>) {
  for (const field of fields) {
    const label = `${prefix}${field.label}`
    if (field.kind === 'list') {
      const items = (value[field.key] as Values[]) ?? []
      out.set(`${label} (number of items)`, String(items.length))
      items.forEach((item, i) => flatten(field.item_fields ?? [], item ?? {}, `${label} ${i + 1} → `, out))
    } else {
      out.set(label, String(value[field.key] ?? ''))
    }
  }
}

/** Field-by-field differences between what is live and the draft, in reading order. */
export function changesFor(page: SitePage, draft: SitePage['draft']): Change[] {
  const changes: Change[] = []
  for (const section of page.sections) {
    const before = new Map<string, string>()
    const after = new Map<string, string>()
    flatten(section.fields, page.published[section.id] ?? {}, `${section.label} → `, before)
    flatten(section.fields, draft[section.id] ?? {}, `${section.label} → `, after)
    for (const key of new Set([...before.keys(), ...after.keys()])) {
      const was = before.get(key) ?? '(none)'
      const now = after.get(key) ?? '(removed)'
      if (was !== now) changes.push({ where: key, was, now })
    }
  }
  return changes
}

export function draftErrors(page: SitePage, draft: SitePage['draft']): string[] {
  return page.sections.flatMap((s) => sectionErrors(s.fields, draft[s.id] ?? {}, `${s.label} → `))
}

/** "Review & publish": every change shown as was / now; publishing is blocked while anything needs fixing. */
export function ReviewDialog({
  page, draft, busy, onClose, onPublish,
}: { page: SitePage; draft: SitePage['draft']; busy: boolean; onClose: () => void; onPublish: () => void }) {
  const changes = changesFor(page, draft)
  const errors = draftErrors(page, draft)
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Review and publish">
      <button type="button" aria-label="Close" className="absolute inset-0 animate-fade-in bg-ink/30" onClick={onClose} />
      <div className="relative flex max-h-[85vh] w-full max-w-2xl animate-slide-in flex-col overflow-hidden rounded-2xl bg-surface shadow-pop">
        <header className="flex items-start justify-between gap-4 border-b border-line px-6 py-5">
          <div>
            <h2 className="text-lg font-medium text-ink">Review & publish: {page.label}</h2>
            <p className="mt-0.5 text-sm text-muted">
              {changes.length === 0 ? 'No differences from the live page.' : `${changes.length} change${changes.length === 1 ? '' : 's'} will go live for every visitor.`}
            </p>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-subtle hover:bg-hover hover:text-ink" aria-label="Close"><X className="size-5" /></button>
        </header>
        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-6 py-5">
          {errors.length > 0 && (
            <div className="rounded-xl bg-bad-soft p-4 text-sm text-bad ring-1 ring-bad/20" role="alert">
              <p className="flex items-center gap-2 font-medium"><CircleAlert className="size-4" /> Fix these before publishing</p>
              <ul className="mt-2 list-disc space-y-1 pl-6">{errors.map((e) => <li key={e}>{e}</li>)}</ul>
            </div>
          )}
          {changes.map((c) => (
            <div key={c.where} className="rounded-xl bg-canvas p-4 shadow-card">
              <p className="text-xs font-medium text-ink-2">{c.where}</p>
              <div className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
                <p className="rounded-lg bg-bad-soft/60 px-3 py-2 whitespace-pre-line text-ink-2"><span className="block text-[11px] font-medium text-bad">Was</span>{c.was || '(empty)'}</p>
                <p className="rounded-lg bg-ok-soft px-3 py-2 whitespace-pre-line text-ink"><span className="block text-[11px] font-medium text-ok">Now</span>{c.now || '(empty)'}</p>
              </div>
            </div>
          ))}
        </div>
        <footer className="flex items-center justify-end gap-2 border-t border-line px-6 py-4">
          <Button variant="ghost" onClick={onClose}>Keep editing</Button>
          <Button variant="brand" icon={<Send className="size-4" />} loading={busy} disabled={errors.length > 0 || changes.length === 0} onClick={onPublish}>
            Publish to the website
          </Button>
        </footer>
      </div>
    </div>
  )
}
