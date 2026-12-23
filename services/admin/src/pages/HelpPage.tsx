import { ArrowRight, Check, Lightbulb, X } from 'lucide-react'
import { useMemo } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { SearchInput, SegmentedControl, Select } from '@propdocs/shared/ui/Form'

import { useAccess } from '../api/access'
import { pageGuide, ROLES, roleLabel } from '../help/knowledge'
import type { RoleId } from '../help/knowledge'
import { PageHeader } from '../layout/PageHeader'
import { NAV_SECTIONS } from '../layout/navigation'

const ROLE_FILTERS: { id: RoleId | 'any'; label: string }[] = [
  { id: 'any', label: 'Everyone' }, ...ROLES.map((r) => ({ id: r.id as RoleId, label: r.label })),
]

/** The knowledge base in two tabs: the roles, and a guide to every page shown one at a time beside the list. The
 * Pages tab fills the window and each side scrolls on its own, so nothing is cut off or needs a long scroll. The tab,
 * chosen page, search and role live in the address (?tab=, ?page=, ?q=, ?role=). */
export function HelpPage() {
  const { user } = useAccess()
  const [params, setParams] = useSearchParams()
  const query = params.get('q') ?? ''
  const tab = params.get('tab') === 'roles' ? 'roles' : 'pages'
  const roleFilter = (params.get('role') ?? 'any') as RoleId | 'any'
  const update = (patch: Record<string, string>) => setParams((p) => {
    const next = new URLSearchParams(p)
    for (const [k, v] of Object.entries(patch)) { if (v) next.set(k, v); else next.delete(k) }
    return next
  }, { replace: true })

  // The list follows the sidebar's sections, so a page sits where people already look for it.
  const sections = useMemo(() => {
    const q = query.trim().toLowerCase()
    return NAV_SECTIONS.map((s) => ({
      title: s.title,
      items: s.items.map((item) => ({ item, guide: pageGuide(item.to) })).filter(({ guide }) => guide
        && (roleFilter === 'any' || guide.roles.includes(roleFilter))
        && (!q || [guide.title, guide.purpose, ...guide.youCan, guide.tip ?? '', ...(guide.tabs ?? []).flat()].join(' ').toLowerCase().includes(q))),
    })).filter((s) => s.items.length)
  }, [query, roleFilter])
  const visible = sections.flatMap((s) => s.items)
  const selected = visible.find(({ item }) => item.to === params.get('page')) ?? visible[0]
  const guide = selected?.guide
  const Icon = selected?.item.icon
  const mayOpen = guide && (!user || guide.roles.includes(user.role as RoleId))

  return (
    <>
      <PageHeader
        title="Help"
        description="A short guide to every page, and what each role can do. The “?” beside a page’s title opens the same guide."
      />
      <SegmentedControl
        className="mb-4"
        value={tab}
        onChange={(v) => update({ tab: v === 'pages' ? '' : v })}
        options={[
          { value: 'pages', label: 'Pages', count: NAV_SECTIONS.flatMap((s) => s.items).length },
          { value: 'roles', label: 'Roles', count: ROLES.length },
        ]}
      />

      {tab === 'roles' && (
      <section aria-label="Roles and what they can do">
        <div className="grid gap-4 md:grid-cols-3">
          {ROLES.map((role) => (
            <article key={role.id} className={cx('rounded-2xl bg-surface p-4 shadow-card', user?.role === role.id && 'ring-2 ring-primary')}>
              <div className="flex items-center justify-between gap-2">
                <h4 className="font-medium text-ink">{role.label}</h4>
                {user?.role === role.id && <span className="rounded-full bg-primary px-2 py-0.5 text-[11px] font-medium text-white">Your role</span>}
              </div>
              <p className="mt-1 text-sm text-muted">{role.oneLine}</p>
              <ul className="mt-3 space-y-1 text-[13px]">
                {role.can.map((item) => (
                  <li key={item} className="flex gap-2 text-ink-2"><Check className="mt-0.5 size-3.5 shrink-0 text-ok" aria-hidden /> {item}</li>
                ))}
                {role.cannot.map((item) => (
                  <li key={item} className="flex gap-2 text-muted"><X className="mt-0.5 size-3.5 shrink-0 text-subtle" aria-hidden /> {item}</li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </section>
      )}

      {tab === 'pages' && (
      <section aria-label="Page guide">
        <div className="mb-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_14rem]">
          <SearchInput value={query} onChange={(v) => update({ q: v })} placeholder="Search every guide, e.g. publish" aria-label="Search the help centre" />
          <Select value={roleFilter} onChange={(e) => update({ role: e.target.value === 'any' ? '' : e.target.value })} aria-label="Pages used by">
            {ROLE_FILTERS.map((r) => <option key={r.id} value={r.id}>{r.id === 'any' ? 'Pages for every role' : `Pages for ${r.label.toLowerCase()}`}</option>)}
          </Select>
        </div>
        <Select className="mb-3 md:hidden" value={selected?.item.to ?? ''} onChange={(e) => update({ page: e.target.value })} aria-label="Page">
          {visible.map(({ item }) => <option key={item.to} value={item.to}>{item.label}</option>)}
        </Select>
        {/* Fills the window below the header; each side scrolls on its own. */}
        <div className="grid overflow-hidden rounded-2xl bg-surface shadow-card md:h-[calc(100dvh-18.5rem)] md:min-h-[24rem] md:grid-cols-[15rem_minmax(0,1fr)]">
          <aside className="hidden bg-canvas p-2 [overflow-anchor:none] md:block md:overflow-y-auto md:border-r md:border-line">
            <nav className="space-y-2" aria-label="Pages">
              {sections.length === 0 && <p className="px-2 text-sm text-muted">Nothing matches “{query}”.</p>}
              {sections.map((s) => (
                <div key={s.title}>
                  {s.title && <p className="px-2 pt-2 text-xs font-medium text-muted">{s.title}</p>}
                  <ul className="mt-1 space-y-0.5">
                    {s.items.map(({ item }) => {
                      const ItemIcon = item.icon
                      const active = item.to === selected?.item.to
                      return (
                        <li key={item.to}>
                          <button
                            type="button"
                            aria-current={active ? 'page' : undefined}
                            onClick={() => update({ page: item.to })}
                            className={cx('flex w-full items-center gap-2.5 rounded-lg px-2 py-1 text-left text-[13px]',
                              active ? 'bg-surface font-medium text-ink shadow-card' : 'text-ink-2 hover:bg-hover')}
                          >
                            <ItemIcon className={cx('size-4', active ? 'text-primary' : 'text-subtle')} aria-hidden />
                            {item.label}
                          </button>
                        </li>
                      )
                    })}
                  </ul>
                </div>
              ))}
            </nav>
          </aside>

          {guide && Icon ? (
            <article key={guide.path} className="p-4 [overflow-anchor:none] sm:p-6 md:overflow-y-auto" aria-live="polite">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-primary-soft text-primary"><Icon className="size-5" aria-hidden /></span>
                  <div>
                    <h4 className="text-lg font-medium text-ink">{guide.title}</h4>
                    <p className="mt-0.5 max-w-2xl text-sm text-muted">{guide.purpose}</p>
                  </div>
                </div>
                {mayOpen && (
                  <Link to={guide.path} className="inline-flex h-9 items-center gap-1.5 rounded-full bg-primary px-3.5 text-sm font-medium text-white shadow-primary hover:bg-primary-hover">
                    Open {guide.title} <ArrowRight className="size-4" aria-hidden />
                  </Link>
                )}
              </div>

              {guide.tip && (
                <p className="mt-4 flex gap-2 rounded-xl bg-primary-soft p-3 text-sm text-ink-2">
                  <Lightbulb className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden /> {guide.tip}
                </p>
              )}
              <div className="mt-5 grid gap-6 lg:grid-cols-2">
                <div>
                  <p className="text-sm font-medium text-ink">What you can do</p>
                  <ul className="mt-2 space-y-1.5 text-sm text-ink-2">
                    {guide.youCan.map((item) => (
                      <li key={item} className="flex gap-2"><Check className="mt-0.5 size-4 shrink-0 text-ok" aria-hidden /> {item}</li>
                    ))}
                  </ul>
                </div>
                <div className="space-y-5">
                  <div>
                    <p className="text-sm font-medium text-ink">Who uses it</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {guide.roles.map((r) => <Badge key={r} tone={r === user?.role ? 'info' : 'neutral'}>{roleLabel(r)}</Badge>)}
                    </div>
                  </div>
                  {guide.tabs && (
                    <div>
                      <p className="text-sm font-medium text-ink">Tabs on this page</p>
                      <dl className="mt-2 divide-y divide-line rounded-xl ring-1 ring-line">
                        {guide.tabs.map(([name, what]) => (
                          <div key={name} className="grid grid-cols-[8rem_1fr] gap-3 px-3 py-2 text-sm">
                            <dt className="font-medium text-ink">{name}</dt><dd className="text-ink-2">{what}</dd>
                          </div>
                        ))}
                      </dl>
                    </div>
                  )}
                </div>
              </div>

            </article>
          ) : (
            <p className="p-6 text-sm text-muted">Pick a page on the left.</p>
          )}
        </div>
      </section>
      )}
    </>
  )
}
