import { Check, Search, X } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'

import { useAccess } from '../api/access'
import { PAGES, ROLES, roleLabel } from '../help/knowledge'
import { PageHeader } from '../layout/AppShell'

/** The knowledge base: every role and its scope, then a short guide to every page, searchable. */
export function HelpPage() {
  const { user } = useAccess()
  const [query, setQuery] = useState('')
  const pages = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return PAGES
    return PAGES.filter((p) => [p.title, p.purpose, ...p.youCan, p.tip ?? ''].join(' ').toLowerCase().includes(q))
  }, [query])

  return (
    <>
      <PageHeader
        title="Help centre"
        description="What each role is for, and what every page in the console does. Every page also has an About this page button at the top."
      />

      <section aria-labelledby="roles">
        <h3 id="roles" className="text-sm font-medium text-ink">Roles and what they can do</h3>
        <div className="mt-3 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {ROLES.map((role) => (
            <article
              key={role.id}
              className={cx('rounded-2xl bg-surface p-5 shadow-card', user?.role === role.id && 'ring-2 ring-primary')}
            >
              <div className="flex items-center justify-between gap-2">
                <h4 className="font-medium text-ink">{role.label}</h4>
                {user?.role === role.id && <span className="rounded-full bg-primary px-2 py-0.5 text-[11px] font-medium text-white">Your role</span>}
              </div>
              <p className="mt-1 text-sm text-muted">{role.oneLine}</p>
              <ul className="mt-4 space-y-1.5 text-sm">
                {role.can.map((item) => (
                  <li key={item} className="flex gap-2 text-ink-2"><Check className="mt-0.5 size-4 shrink-0 text-ok" aria-hidden /> {item}</li>
                ))}
                {role.cannot.map((item) => (
                  <li key={item} className="flex gap-2 text-muted"><X className="mt-0.5 size-4 shrink-0 text-subtle" aria-hidden /> {item}</li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </section>

      <section aria-labelledby="pages" className="mt-10">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h3 id="pages" className="text-sm font-medium text-ink">Pages</h3>
          <label className="relative w-full max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-subtle" aria-hidden />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search the guide, e.g. publish"
              aria-label="Search the help centre"
              className="h-9 w-full rounded-lg bg-surface pr-3 pl-9 text-sm text-ink shadow-card-strong outline-none ring-inset focus:ring-2 focus:ring-primary"
            />
          </label>
        </div>
        <div className="mt-3 overflow-hidden rounded-2xl bg-surface shadow-card">
          {pages.length === 0 && <p className="p-6 text-sm text-muted">Nothing matches “{query}”.</p>}
          {pages.map((page) => (
            <details key={page.path} className="group border-b border-line last:border-0">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 hover:bg-hover">
                <span>
                  <span className="font-medium text-ink">{page.title}</span>
                  <span className="mt-0.5 block text-sm text-muted">{page.purpose}</span>
                </span>
                <span className="shrink-0 text-xs text-subtle group-open:hidden">Show</span>
                <span className="hidden shrink-0 text-xs text-subtle group-open:inline">Hide</span>
              </summary>
              <div className="grid gap-5 px-5 pb-5 md:grid-cols-[1.4fr_1fr]">
                <div>
                  <p className="text-xs font-medium tracking-wide text-subtle uppercase">What you can do</p>
                  <ul className="mt-2 space-y-1.5 text-sm text-ink-2">
                    {page.youCan.map((item) => <li key={item}>· {item}</li>)}
                  </ul>
                  {page.tip && <p className="mt-3 rounded-lg bg-primary-soft p-3 text-sm text-ink-2">{page.tip}</p>}
                </div>
                <div>
                  <p className="text-xs font-medium tracking-wide text-subtle uppercase">Who uses it</p>
                  <p className="mt-2 text-sm text-ink-2">{page.roles.map(roleLabel).join(', ')}</p>
                  {page.tabs && (
                    <>
                      <p className="mt-4 text-xs font-medium tracking-wide text-subtle uppercase">Tabs</p>
                      <p className="mt-2 text-sm text-ink-2">{page.tabs.map(([name]) => name).join(' · ')}</p>
                    </>
                  )}
                  {(!user || page.roles.includes(user.role as never)) && (
                    <Link to={page.path} className="mt-3 inline-block text-sm font-medium text-primary hover:underline">Open {page.title} →</Link>
                  )}
                </div>
              </div>
            </details>
          ))}
        </div>
      </section>
    </>
  )
}
