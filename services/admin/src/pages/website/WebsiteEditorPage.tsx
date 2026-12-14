import { History, Monitor, RotateCcw, Save, Send, Smartphone, Undo2 } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { cx, formatRelative } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Spinner } from '@propdocs/shared/ui/Feedback'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { SitePage } from '../../api/platform'
import { useRevisions, useSiteAction, useSitePages } from '../../api/platform'
import { SectionForm } from './SectionForm'

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'
const WEBSITE_ORIGIN = new URL(WEBSITE_URL).origin
type Draft = SitePage['draft']

function HistoryMenu({ pageId, onRestore }: { pageId: string; onRestore: (id: number) => void }) {
  const [open, setOpen] = useState(false)
  const revisions = useRevisions(pageId)
  return (
    <div className="relative">
      <Button size="sm" variant="ghost" icon={<History className="size-4" />} onClick={() => setOpen((v) => !v)}>
        History
      </Button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-72 animate-fade-in rounded-xl bg-surface p-2 shadow-pop shadow-card">
          {revisions.data?.length === 0 && <p className="px-3 py-4 text-sm text-muted">Nothing published yet.</p>}
          {revisions.data?.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => {
                onRestore(r.id)
                setOpen(false)
              }}
              className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm hover:bg-hover"
            >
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

export function WebsiteEditorPage() {
  const pages = useSitePages()
  const action = useSiteAction()
  const toast = useToast()
  const [pageId, setPageId] = useState('home')
  const [drafts, setDrafts] = useState<Record<string, Draft>>({})
  const [device, setDevice] = useState<'desktop' | 'mobile'>('desktop')
  const frame = useRef<HTMLIFrameElement>(null)

  const page = pages.data?.find((p) => p.id === pageId)
  const draft = drafts[pageId] ?? page?.draft
  const dirty = Boolean(page && drafts[pageId] && JSON.stringify(drafts[pageId]) !== JSON.stringify(page.draft))

  const allDrafts = useMemo(() => {
    const out: Record<string, Draft> = {}
    pages.data?.forEach((p) => {
      out[p.id] = drafts[p.id] ?? p.draft
    })
    return out
  }, [pages.data, drafts])

  const sendPreview = useCallback(() => {
    frame.current?.contentWindow?.postMessage({ type: 'pdr-site-preview', content: allDrafts }, WEBSITE_ORIGIN)
  }, [allDrafts])

  useEffect(() => {
    sendPreview()
  }, [sendPreview])
  useEffect(() => {
    const onReady = (event: MessageEvent) => {
      if (event.origin === WEBSITE_ORIGIN && event.data?.type === 'pdr-site-preview-ready') sendPreview()
    }
    window.addEventListener('message', onReady)
    return () => window.removeEventListener('message', onReady)
  }, [sendPreview])

  const run = (kind: 'draft' | 'publish' | 'discard', done: string) => {
    const go = () =>
      action.mutate(
        { pageId, action: kind, content: draft },
        {
          onSuccess: () => {
            setDrafts(({ [pageId]: _, ...rest }) => rest)
            toast.push('ok', done)
            if (kind === 'publish') frame.current?.contentWindow?.location.reload()
          },
          onError: (error) => toast.push('bad', 'Not saved', error.message),
        },
      )
    if (kind === 'publish' && dirty) {
      action.mutate({ pageId, action: 'draft', content: draft }, { onSuccess: go, onError: (e) => toast.push('bad', 'Not saved', e.message) })
    } else go()
  }

  if (!pages.data || !page || !draft) return <div className="p-10"><Spinner /></div>
  const pending = dirty || page.has_unpublished
  return (
    <div className="flex h-full min-h-0">
      <div className="flex w-[440px] shrink-0 flex-col border-r border-line bg-surface">
        <div className="border-b border-line px-5 pt-5 pb-3">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-medium text-ink">Website editor</h2>
            {pending ? <Badge tone="warn" dot>Unpublished changes</Badge> : <Badge tone="ok" dot>Live · v{page.version}</Badge>}
          </div>
          <p className="mt-1 text-xs text-muted">Edit words and contact details. Layout, colours and fonts stay fixed by design.</p>
          <div className="mt-4 flex gap-1 rounded-lg bg-canvas p-1 shadow-card">
            {pages.data.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setPageId(p.id)}
                className={cx(
                  'flex-1 rounded-md px-2 py-1.5 text-xs font-medium transition',
                  p.id === pageId ? 'bg-surface text-ink shadow-card' : 'text-muted hover:text-ink',
                )}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>
        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-5">
          {page.sections.map((section) => (
            <SectionForm
              key={section.id}
              section={section}
              value={draft[section.id] ?? {}}
              onChange={(next) => setDrafts((d) => ({ ...d, [pageId]: { ...draft, [section.id]: next } }))}
            />
          ))}
        </div>
        <div className="flex items-center gap-2 border-t border-line bg-surface px-5 py-3">
          <Button size="sm" icon={<Save className="size-4" />} disabled={!dirty} loading={action.isPending} onClick={() => run('draft', 'Draft saved')}>
            Save draft
          </Button>
          <Button size="sm" variant="ghost" icon={<Undo2 className="size-4" />} disabled={!pending} onClick={() => {
            setDrafts(({ [pageId]: _, ...rest }) => rest)
            if (page.has_unpublished) run('discard', 'Draft discarded')
          }}>
            Discard
          </Button>
          <span className="flex-1" />
          <Button size="sm" variant="brand" icon={<Send className="size-4" />} disabled={!pending} loading={action.isPending} onClick={() => run('publish', 'Published to the website')}>
            Publish
          </Button>
        </div>
      </div>

      <div className="flex min-w-0 flex-1 flex-col bg-canvas">
        <div className="flex items-center justify-between border-b border-line bg-surface px-5 py-2.5">
          <div className="flex items-center gap-2 text-xs text-muted">
            <span className="size-2 rounded-full bg-copper" /> Live preview of your draft · {WEBSITE_URL}{page.path}
          </div>
          <div className="flex items-center gap-1">
            <HistoryMenu pageId={pageId} onRestore={(id) => action.mutate({ pageId, action: 'restore', revisionId: id }, {
              onSuccess: () => toast.push('ok', 'Version loaded into the draft', 'Review it, then publish.'),
            })} />
            <Button size="xs" variant={device === 'desktop' ? 'secondary' : 'ghost'} aria-label="Desktop preview" onClick={() => setDevice('desktop')}>
              <Monitor className="size-4" />
            </Button>
            <Button size="xs" variant={device === 'mobile' ? 'secondary' : 'ghost'} aria-label="Mobile preview" onClick={() => setDevice('mobile')}>
              <Smartphone className="size-4" />
            </Button>
          </div>
        </div>
        <div className="min-h-0 flex-1 overflow-auto p-5">
          <iframe
            ref={frame}
            key={page.path}
            title="Website preview"
            src={`${WEBSITE_URL}${page.path}?preview=1`}
            onLoad={sendPreview}
            className={cx(
              'mx-auto h-full rounded-xl bg-surface shadow-pop shadow-card transition-all',
              device === 'desktop' ? 'w-full' : 'w-[390px]',
            )}
          />
        </div>
      </div>
    </div>
  )
}
