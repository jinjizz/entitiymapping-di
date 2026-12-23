import { ArrowLeft, Braces, History, LayoutList, Monitor, MousePointerClick, PanelsTopLeft, RotateCcw, Save, Send, Smartphone, Tablet, Undo2 } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { cx, formatRelative } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Spinner } from '@propdocs/shared/ui/Feedback'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useSiteLibrary } from '../../api/access'
import type { SitePage } from '../../api/platform'
import { useRevisions, useSiteAction, useSitePages } from '../../api/platform'
import { websiteUrl } from '../../lib/links'
import { ReviewDialog, changesFor, draftErrors } from './ReviewDialog'
import { SectionForm } from './SectionForm'

/** The website's address is set in the console, so it is read when it is needed. */
const websiteOrigin = () => new URL(websiteUrl()).origin
const DEVICES = { desktop: { icon: Monitor, width: 'w-full', label: 'Computer' }, tablet: { icon: Tablet, width: 'w-[820px]', label: 'Tablet' }, phone: { icon: Smartphone, width: 'w-[390px]', label: 'Phone' } }
type Device = keyof typeof DEVICES
type View = 'visual' | 'list'
type Draft = SitePage['draft']

// The editor remembers how each person likes to work (view and device), like the rest of the console's pickers.
const remember = <T extends string>(key: string, fallback: T, allowed: readonly T[]): T => {
  try {
    const value = localStorage.getItem(key) as T | null
    return value && allowed.includes(value) ? value : fallback
  } catch {
    return fallback
  }
}
const keep = (key: string, value: string) => { try { localStorage.setItem(key, value) } catch { /* private mode */ } }

/** A copy of ``obj`` with the value at ``path`` replaced (``items.2.title`` walks into lists). */
function setPath(obj: unknown, path: string[], value: string): unknown {
  if (path.length === 0) return value
  const [head, ...rest] = path
  if (Array.isArray(obj)) {
    const copy = [...obj]
    copy[Number(head)] = setPath(copy[Number(head)], rest, value)
    return copy
  }
  const record = (obj ?? {}) as Record<string, unknown>
  return { ...record, [head]: setPath(record[head], rest, value) }
}

function HistoryMenu({ pageId, onRestore }: { pageId: string; onRestore: (id: number) => void }) {
  const [open, setOpen] = useState(false)
  const revisions = useRevisions(pageId)
  return (
    <div className="relative">
      <Button size="sm" variant="ghost" icon={<History className="size-4" />} onClick={() => setOpen((v) => !v)}>Versions</Button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-72 animate-fade-in rounded-xl bg-surface p-2 shadow-pop">
          <p className="px-3 pt-1 pb-2 text-xs text-muted">Loading a version puts it in your draft. Nothing changes on the website until you publish.</p>
          {revisions.data?.length === 0 && <p className="px-3 py-3 text-sm text-muted">Nothing published yet.</p>}
          {revisions.data?.map((r) => (
            <button key={r.id} type="button" onClick={() => { onRestore(r.id); setOpen(false) }} className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm hover:bg-hover">
              <span>
                <span className="font-medium text-ink">Version {r.version}</span>
                <span className="block text-xs text-muted">{r.actor} · {formatRelative(r.created_at)}</span>
              </span>
              <RotateCcw className="size-4 text-subtle" />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function Placeholders() {
  const library = useSiteLibrary()
  const [open, setOpen] = useState(false)
  return (
    <div className="rounded-lg bg-canvas text-xs shadow-card">
      <button type="button" onClick={() => setOpen((v) => !v)} className="flex w-full items-center gap-2 px-3 py-2 text-left text-muted hover:text-ink">
        <Braces className="size-3.5" /> Placeholders keep numbers and contact details current
      </button>
      {open && (
        <ul className="space-y-1 border-t border-line px-3 py-2">
          {library.data?.placeholders.map((p) => (
            <li key={p.token} className="flex justify-between gap-2"><code className="font-mono text-primary">{p.token}</code><span className="text-muted">{p.label}</span></li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function WebsiteEditorPage() {
  const pages = useSitePages()
  const action = useSiteAction()
  const toast = useToast()
  const [pageId, setPageId] = useState('home')
  const [drafts, setDrafts] = useState<Record<string, Draft>>({})
  const [openSection, setOpenSection] = useState<string | null>(null)
  const [device, setDeviceState] = useState<Device>(() => remember('pdr-editor-device', 'desktop', ['desktop', 'tablet', 'phone'] as const))
  const [view, setViewState] = useState<View>(() => remember('pdr-editor-view', 'visual', ['visual', 'list'] as const))
  const setDevice = (d: Device) => { setDeviceState(d); keep('pdr-editor-device', d) }
  const setView = (v: View) => { setViewState(v); keep('pdr-editor-view', v) }
  const scrollPreview = useRef(false)
  const [reviewing, setReviewing] = useState(false)
  const frame = useRef<HTMLIFrameElement>(null)

  const page = pages.data?.find((p) => p.id === pageId)
  const draft = drafts[pageId] ?? page?.draft
  const isDirty = useCallback((id: string) => {
    const p = pages.data?.find((x) => x.id === id)
    return Boolean(p && drafts[id] && JSON.stringify(drafts[id]) !== JSON.stringify(p.draft))
  }, [pages.data, drafts])
  const dirty = isDirty(pageId)
  const anyDirty = pages.data?.some((p) => isDirty(p.id)) ?? false

  const allDrafts = useMemo(() => {
    const out: Record<string, Draft> = {}
    pages.data?.forEach((p) => { out[p.id] = drafts[p.id] ?? p.draft })
    return out
  }, [pages.data, drafts])

  const sendPreview = useCallback(() => {
    frame.current?.contentWindow?.postMessage({ type: 'pdr-site-preview', content: allDrafts }, websiteOrigin())
  }, [allDrafts])
  useEffect(() => { sendPreview() }, [sendPreview])

  // Tell the preview what each part is called (for the name tag) and which part is open here.
  const labels = useMemo(() => Object.fromEntries((pages.data ?? []).flatMap((p) => p.sections.map((s) => [`${p.id}.${s.id}`, s.label]))), [pages.data])
  const sendUi = useCallback(() => {
    frame.current?.contentWindow?.postMessage({ type: 'pdr-site-ui', labels, selected: openSection ? `${pageId}.${openSection}` : null, scroll: scrollPreview.current }, websiteOrigin())
    scrollPreview.current = false
  }, [labels, openSection, pageId])
  useEffect(() => { sendUi() }, [sendUi])
  const pick = (sectionId: string | null) => { scrollPreview.current = true; setOpenSection(sectionId) }

  // The preview reports when it is ready, and which part was clicked: open that section here.
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (event.origin !== websiteOrigin()) return
      if (event.data?.type === 'pdr-site-preview-ready') sendPreview()
      if (event.data?.type === 'pdr-site-ui-ready') sendUi()
      // Text typed straight into the preview: write it into that section of the page's draft.
      if (event.data?.type === 'pdr-site-field') {
        const [target, section] = String(event.data.target ?? '').split('.')
        const field = String(event.data.field ?? '')
        const source = pages.data?.find((p) => p.id === target)
        if (!source || !section || !field || typeof event.data.value !== 'string') return
        setDrafts((d) => {
          const current = d[target] ?? source.draft
          const next = setPath(current[section] as Record<string, unknown>, field.split('.'), event.data.value)
          return { ...d, [target]: { ...current, [section]: next } as Draft }
        })
      }
      if (event.data?.type === 'pdr-site-edit') {
        const [target, section] = String(event.data.target ?? '').split('.')
        if (!pages.data?.some((p) => p.id === target)) return
        setPageId(target)
        setOpenSection(section)
        requestAnimationFrame(() => document.getElementById(`section-${section}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
      }
    }
    window.addEventListener('message', onMessage)
    return () => window.removeEventListener('message', onMessage)
  }, [sendPreview, sendUi, pages.data])

  useEffect(() => {
    if (!anyDirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [anyDirty])

  const forget = (id: string) => setDrafts(({ [id]: _, ...rest }) => rest)
  const fail = (e: Error) => toast.push('bad', 'Not saved', e.message)
  const saveDraft = (then?: () => void) =>
    action.mutate({ pageId, action: 'draft', content: draft }, { onSuccess: () => { forget(pageId); if (then) then(); else toast.push('ok', 'Draft saved', 'Only editors see it until you publish.') }, onError: fail })
  const publish = () => {
    const go = () => action.mutate({ pageId, action: 'publish' }, {
      onSuccess: () => { forget(pageId); setReviewing(false); toast.push('ok', 'Published to the website'); frame.current?.contentWindow?.location.reload() },
      onError: fail,
    })
    if (dirty) saveDraft(go)
    else go()
  }

  if (!pages.data || !page || !draft) return <div className="p-10"><Spinner /></div>
  const pending = dirty || page.has_unpublished
  const errors = draftErrors(page, draft)
  const changed = new Set(changesFor(page, draft).map((c) => c.where.split(' → ')[0]))
  const selected = page.sections.find((x) => x.id === openSection)
  const sectionForm = (section: typeof page.sections[number], open: boolean, onToggle: () => void) => (
    <SectionForm
      key={section.id}
      section={section}
      value={draft[section.id] ?? {}}
      open={open}
      changed={changed.has(section.label)}
      onToggle={onToggle}
      onChange={(next) => setDrafts((d) => ({ ...d, [pageId]: { ...draft, [section.id]: next } }))}
    />
  )

  return (
    <div className="flex h-full min-h-0 flex-col">
      {/* One bar for the whole editor: which page, how to view it, and what to do with the changes. */}
      <div className="flex flex-wrap items-center gap-3 border-b border-line bg-surface px-4 py-2.5">
        <select
          aria-label="Page"
          value={pageId}
          onChange={(e) => { setPageId(e.target.value); setOpenSection(null) }}
          className="h-9 min-w-48 rounded-lg bg-surface px-3 text-sm font-medium text-ink shadow-card-strong outline-none focus:ring-2 focus:ring-primary"
        >
          {pages.data.map((p) => (
            <option key={p.id} value={p.id}>{p.label}{isDirty(p.id) ? ' · unsaved' : p.has_unpublished ? ' · draft' : ''}</option>
          ))}
        </select>
        {pending ? <Badge tone="warn" dot>Not published yet</Badge> : <Badge tone="ok" dot>Live · version {page.version}</Badge>}
        <span className="flex-1" />
        <div className="hidden items-center rounded-full bg-canvas p-0.5 lg:flex" role="group" aria-label="View">
          {([['visual', PanelsTopLeft, 'Visual'], ['list', LayoutList, 'List']] as const).map(([v, Icon, label]) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}
              className={cx('inline-flex h-7 items-center gap-1.5 rounded-full px-3 text-xs font-medium', view === v ? 'bg-surface text-ink shadow-card' : 'text-muted hover:text-ink')}>
              <Icon className="size-3.5" /> {label}
            </button>
          ))}
        </div>
        <div className="hidden items-center gap-0.5 lg:flex">
          {(Object.keys(DEVICES) as Device[]).map((d) => {
            const Icon = DEVICES[d].icon
            return (
              <Button key={d} size="xs" variant={device === d ? 'secondary' : 'ghost'} aria-label={`${DEVICES[d].label} width`} aria-pressed={device === d} onClick={() => setDevice(d)}>
                <Icon className="size-4" />
              </Button>
            )
          })}
        </div>
        <HistoryMenu pageId={pageId} onRestore={(id) => action.mutate({ pageId, action: 'restore', revisionId: id }, { onSuccess: () => { forget(pageId); toast.push('ok', 'Version loaded into your draft', 'Review it, then publish.') } })} />
        <span className="hidden h-6 w-px bg-line lg:block" aria-hidden />
        <Button size="sm" variant="ghost" icon={<Undo2 className="size-4" />} disabled={!pending} onClick={() => {
          forget(pageId)
          if (page.has_unpublished) action.mutate({ pageId, action: 'discard' }, { onSuccess: () => toast.push('ok', 'Back to the live version') })
        }}>Undo all</Button>
        <Button size="sm" icon={<Save className="size-4" />} disabled={!dirty || errors.length > 0} loading={action.isPending} onClick={() => saveDraft()}>Save draft</Button>
        <Button size="sm" variant="primary" icon={<Send className="size-4" />} disabled={!pending} onClick={() => setReviewing(true)}>Review & publish</Button>
      </div>

      <div className="flex min-h-0 flex-1">
        {/* The real page, like a document in a viewer. */}
        <div className="hidden min-w-0 flex-1 overflow-auto bg-canvas p-5 lg:block">
          <iframe
            ref={frame}
            key={page.path}
            title="Website preview"
            src={`${websiteUrl()}${page.path}?preview=1`}
            onLoad={() => { sendPreview(); sendUi() }}
            className={cx('mx-auto h-full max-w-full rounded-xl bg-surface shadow-pop transition-all', DEVICES[device].width)}
          />
        </div>

        <aside className="flex w-full flex-col bg-surface lg:w-[420px] lg:shrink-0 lg:border-l lg:border-line">
          {view === 'visual' && selected ? (
            <>
              <div className="flex items-center gap-2 border-b border-line px-4 py-3">
                <Button size="xs" variant="ghost" icon={<ArrowLeft className="size-4" />} onClick={() => pick(null)}>All parts</Button>
                <span className="truncate text-sm font-medium text-ink">{selected.label}</span>
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4">{sectionForm(selected, true, () => pick(null))}</div>
            </>
          ) : view === 'visual' ? (
            <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
              <p className="flex items-start gap-2 text-sm text-ink-2">
                <MousePointerClick className="mt-0.5 size-4 shrink-0 text-primary" />
                <span className="lg:hidden">Pick a part of the page to change its words and photos. On a computer you also see the page as you edit.</span>
                <span className="hidden lg:inline">Point at a part of the page to see its name, click it to edit it here. Click a heading or sentence to type over it; Enter keeps it.</span>
              </p>
              <h3 className="mt-6 text-sm font-medium text-ink">Parts of this page</h3>
              <ul className="mt-2 divide-y divide-line rounded-lg ring-1 ring-line">
                {page.sections.map((section) => (
                  <li key={section.id}>
                    <button type="button" onClick={() => pick(section.id)} className="flex w-full items-center justify-between px-3 py-2.5 text-left text-sm text-ink hover:bg-hover">
                      {section.label}
                      {changed.has(section.label) && <span className="size-2 rounded-full bg-warn" aria-label="changed" />}
                    </button>
                  </li>
                ))}
              </ul>
              <div className="mt-6"><Placeholders /></div>
            </div>
          ) : (
            <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-4">
              <Placeholders />
              {page.sections.map((section) => sectionForm(section, openSection === section.id, () => pick(openSection === section.id ? null : section.id)))}
            </div>
          )}
          {errors.length > 0 && (
            <p className="border-t border-line bg-bad-soft px-4 py-2 text-xs text-bad">{errors.length} thing{errors.length > 1 ? 's' : ''} to fix before saving: {errors[0]}</p>
          )}
        </aside>
      </div>
      {reviewing && <ReviewDialog page={page} draft={draft} busy={action.isPending} onClose={() => setReviewing(false)} onPublish={publish} />}
    </div>
  )
}
