import { CircleHelp, Lightbulb, PanelsTopLeft, UserCheck, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link, useLocation } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'

import { useAccess } from '../api/access'
import { pageGuide, roleLabel } from './knowledge'

/** "About this page": what the page is for, what you can do here and which roles use it. */
export function PageHelp() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const { user } = useAccess()
  const guide = pageGuide(pathname)

  useEffect(() => {
    setOpen(false)
  }, [pathname])
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  if (!guide) return null
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="pressable inline-flex h-8 items-center gap-1.5 rounded-full px-3 text-sm text-muted hover:bg-hover hover:text-ink"
      >
        <CircleHelp className="size-4" aria-hidden /> About this page
      </button>
      {/* Portalled to the body: the top bar's backdrop blur would otherwise trap this fixed panel inside the bar. */}
      {open && createPortal(
        <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={`About ${guide.title}`}>
          <button type="button" aria-label="Close" className="absolute inset-0 animate-fade-in bg-ink/20" onClick={() => setOpen(false)} />
          <aside className="relative flex h-full w-full max-w-md animate-slide-in flex-col overflow-y-auto bg-surface shadow-pop">
            <header className="flex items-start justify-between gap-4 border-b border-line px-6 py-5">
              <div>
                <p className="eyebrow text-primary">About this page</p>
                <h2 className="mt-1 text-xl font-medium tracking-tight text-ink">{guide.title}</h2>
              </div>
              <button type="button" onClick={() => setOpen(false)} className="rounded-lg p-1.5 text-subtle hover:bg-hover hover:text-ink" aria-label="Close">
                <X className="size-5" />
              </button>
            </header>
            <div className="space-y-6 px-6 py-6">
              <p className="text-[15px] leading-7 text-ink-2">{guide.purpose}</p>
              <section>
                <h3 className="text-sm font-medium text-ink">What you can do here</h3>
                <ul className="mt-2 space-y-2">
                  {guide.youCan.map((item) => (
                    <li key={item} className="flex gap-2.5 text-sm text-ink-2">
                      <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" aria-hidden /> {item}
                    </li>
                  ))}
                </ul>
              </section>
              {guide.tabs && (
                <section>
                  <h3 className="flex items-center gap-1.5 text-sm font-medium text-ink">
                    <PanelsTopLeft className="size-4 text-subtle" aria-hidden /> Tabs on this page
                  </h3>
                  <dl className="mt-2 divide-y divide-line overflow-hidden rounded-xl ring-1 ring-line">
                    {guide.tabs.map(([name, what]) => (
                      <div key={name} className="px-3.5 py-2.5">
                        <dt className="text-sm font-medium text-ink">{name}</dt>
                        <dd className="mt-0.5 text-xs leading-5 text-muted">{what}</dd>
                      </div>
                    ))}
                  </dl>
                </section>
              )}
              <section>
                <h3 className="flex items-center gap-1.5 text-sm font-medium text-ink">
                  <UserCheck className="size-4 text-subtle" aria-hidden /> Who uses it
                </h3>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {guide.roles.map((role) => (
                    <span
                      key={role}
                      className={cx(
                        'rounded-full px-2.5 py-1 text-xs font-medium',
                        user?.role === role ? 'bg-primary text-white' : 'bg-canvas text-ink-2 shadow-card',
                      )}
                    >
                      {roleLabel(role)}
                      {user?.role === role && ' (you)'}
                    </span>
                  ))}
                </div>
              </section>
              {guide.tip && (
                <p className="flex gap-2.5 rounded-xl bg-primary-soft p-4 text-sm leading-6 text-ink-2">
                  <Lightbulb className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden /> {guide.tip}
                </p>
              )}
              <Link to="/help" className="inline-block text-sm font-medium text-primary hover:underline">
                Open the Help centre: every role and page →
              </Link>
            </div>
          </aside>
        </div>,
        document.body,
      )}
    </>
  )
}
