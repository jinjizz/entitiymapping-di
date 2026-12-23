import { ExternalLink, LifeBuoy, LogIn, LogOut, PanelLeftClose, PanelLeftOpen, Search, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router-dom'

import { cx, formatNumber } from '@propdocs/shared/lib/format'
import { IconButton } from '@propdocs/shared/ui/Button'

import { useAccess, useEnquiries } from '../api/access'
import { useMetrics, useSystem } from '../api/hooks'
import { openCommandPalette } from './CommandPalette'
import type { NavItem } from './navigation'
import { visibleSections } from './navigation'

/* Inset sidebar: it sits on the app's gray, and the active row is a raised white tile (shadow-bevel)
 * rather than a coloured fill, so the page panel stays the brightest thing on screen. On a phone the same menu
 * slides in over the page. */

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'
const NARROW_KEY = 'pdr-sidebar-narrow'
const ROW = 'group pressable relative flex h-10 items-center gap-3 rounded-lg px-2.5 text-[15px] leading-none lg:h-8 lg:gap-2.5 lg:text-sm [&:active]:scale-[0.98]'

/** Who is signed in, their role, and a real Sign out (a POST, so a link prefetch can never sign anyone out). */
function UserCard({ narrow }: { narrow: boolean }) {
  const { user, ready } = useAccess()
  if (!ready) return null
  if (!user) {
    return (
      <Link to="/signin" title="Sign in" className={cx(ROW, 'mx-3 mb-3 bg-surface/70 text-ink-2 shadow-tile hover:bg-surface')}>
        <LogIn className="size-4 text-subtle" aria-hidden /> {!narrow && 'Sign in'}
      </Link>
    )
  }
  return (
    <div className={cx('mx-3 mb-3 flex items-center gap-2.5 rounded-xl bg-surface/80 shadow-tile', narrow ? 'flex-col p-1.5' : 'p-2')}>
      <span title={narrow ? `${user.name ?? user.email} · ${user.role_label}` : undefined} className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-medium text-white">
        {(user.name ?? user.email).slice(0, 1).toUpperCase()}
      </span>
      {!narrow && <span className="min-w-0 flex-1 leading-tight">
        <span className="block truncate text-sm font-medium text-ink">{user.name ?? user.email}</span>
        <span className="block truncate text-xs text-muted">{user.role_label}</span>
      </span>}
      <form method="post" action="/api/auth/logout">
        <button type="submit" title="Sign out" aria-label="Sign out" className="pressable flex size-8 cursor-pointer items-center justify-center rounded-lg text-muted hover:bg-hover hover:text-ink">
          <LogOut className="size-4" aria-hidden />
        </button>
      </form>
    </div>
  )
}

/** Narrow (icons only) or full; remembered per browser, toggled with the button or Ctrl+B. */
function useNarrow(): [boolean, () => void] {
  const [narrow, setNarrow] = useState(() => localStorage.getItem(NARROW_KEY) === '1')
  const toggle = () => setNarrow((v) => { localStorage.setItem(NARROW_KEY, v ? '0' : '1'); return !v })
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') { e.preventDefault(); toggle() }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  return [narrow, toggle]
}

/** What waits on people, and whether a service is down, as small marks beside the menu. */
function useMarks(): (item: NavItem) => { count?: number; bad?: boolean } {
  const { can } = useAccess()
  const metrics = useMetrics(can('documents'))
  const enquiries = useEnquiries('NEW', can('enquiries'))
  const system = useSystem(can('platform'))
  const queue = (metrics.data?.by_status.NEEDS_REVIEW ?? 0) + (metrics.data?.by_status.CONFLICT ?? 0)
  const unhealthy = system.isError || (system.data && !(system.data.database.healthy && system.data.engine.healthy && system.data.search.healthy && system.data.orchestrator?.healthy !== false))
  return (item) => {
    if (item.mark === 'review') return { count: queue }
    if (item.mark === 'enquiries') return { count: enquiries.data?.counts.NEW ?? 0 }
    if (item.mark === 'health') return { bad: Boolean(unhealthy) }
    return {}
  }
}

function MenuRow({ item, narrow, count, bad }: { item: NavItem; narrow: boolean; count?: number; bad?: boolean }) {
  return (
    <NavLink to={item.to} end={item.to === '/'} title={narrow ? item.label : undefined}
      className={({ isActive }) => cx(ROW, isActive ? 'bg-surface font-medium text-ink shadow-bevel' : 'text-ink-2 hover:bg-hover hover:text-ink')}>
      {({ isActive }) => (
        <>
          <item.icon className={cx('size-[18px] shrink-0 lg:size-4', isActive ? 'text-primary' : 'text-subtle group-hover:text-ink-2')} aria-hidden />
          {!narrow && <span className="flex-1 truncate">{item.label}</span>}
          {narrow ? Boolean(count || bad) && (
            <span className={cx('absolute top-1 right-1 size-2 rounded-full ring-2 ring-sidebar', bad ? 'bg-bad' : 'bg-warn')} aria-label={bad ? 'needs attention' : 'has new items'} />
          ) : (
            <>
              {Boolean(count) && (
                <span className="rounded-full bg-warn-soft px-1.5 py-0.5 text-[11px] leading-none font-medium text-[#b45309] tabular shadow-[inset_0_0_0_0.5px_rgb(217_119_6/0.35)]">{formatNumber(count ?? 0)}</span>
              )}
              {bad && <span className="size-2 rounded-full bg-bad" aria-label="needs attention" />}
            </>
          )}
        </>
      )}
    </NavLink>
  )
}

function Menu({ narrow, corner }: { narrow: boolean; corner: ReactNode }) {
  const { me } = useAccess()
  const marks = useMarks()
  return (
    <>
      <div className={cx('flex items-center gap-2.5 pt-4 pb-3', narrow ? 'flex-col px-2' : 'px-4')}>
        <img src="/favicon.svg" alt="PropDocs" className="size-8 shrink-0" />
        {!narrow && (
          <div className="min-w-0 flex-1 leading-none">
            <p className="text-[15px] font-medium tracking-[-0.015em] text-ink">PropDocs</p>
            <p className="mt-1 truncate text-xs text-muted">{me?.organisation}</p>
          </div>
        )}
        {corner}
      </div>
      <div className="hidden px-3 pb-2 lg:block">
        <button type="button" onClick={openCommandPalette} title="Search or jump to… (Ctrl K)"
          className={cx('pressable flex h-8 w-full cursor-pointer items-center gap-2 rounded-lg bg-surface/70 text-sm text-muted shadow-[0_0_0_1px_rgb(10_16_36/0.06)] hover:bg-surface hover:text-ink-2', narrow ? 'justify-center' : 'px-2.5')}>
          <Search className="size-4 text-subtle" aria-hidden />
          {!narrow && <span className="flex-1 text-left">Search</span>}
          {!narrow && <kbd className="rounded-md bg-sidebar px-1.5 py-0.5 font-sans text-[10px] font-medium text-muted shadow-tile">Ctrl K</kbd>}
        </button>
      </div>
      <nav className="flex-1 space-y-4 overflow-y-auto px-3 py-2" aria-label="Console">
        {visibleSections(me).map((section, i) => (
          <div key={section.title || 'main'}>
            {section.title && (narrow ? <hr className="mx-2 mb-2 border-line" /> : <p className="mb-1.5 px-2.5 text-xs font-medium text-muted">{section.title}</p>)}
            <ul className="space-y-0.5" aria-label={section.title || (i === 0 ? 'Every day' : undefined)}>
              {section.items.map((item) => <li key={item.to}><MenuRow item={item} narrow={narrow} {...marks(item)} /></li>)}
            </ul>
          </div>
        ))}
      </nav>
      <div className="space-y-0.5 px-3 pt-2 pb-3">
        <NavLink to="/help" title={narrow ? 'Help' : undefined} className={({ isActive }) => cx(ROW, isActive ? 'bg-surface font-medium text-ink shadow-bevel' : 'text-muted hover:bg-hover hover:text-ink')}>
          <LifeBuoy className="size-[18px] shrink-0 text-subtle lg:size-4" aria-hidden /> {!narrow && 'Help'}
        </NavLink>
        <a href={WEBSITE_URL} target="_blank" rel="noreferrer" title={narrow ? 'Open the public website' : undefined} className={cx(ROW, 'text-muted hover:bg-hover hover:text-ink')}>
          <ExternalLink className="size-[18px] shrink-0 text-subtle lg:size-4" aria-hidden /> {!narrow && 'Open the website'}
        </a>
      </div>
      <UserCard narrow={narrow} />
    </>
  )
}

/** Wide screens: always there, full or icons only. */
export function Sidebar() {
  const [narrow, toggle] = useNarrow()
  return (
    <aside className={cx('hidden shrink-0 flex-col text-muted transition-[width] duration-200 lg:flex', narrow ? 'w-[68px]' : 'w-60')}>
      <Menu narrow={narrow} corner={(
        <IconButton label={narrow ? 'Expand the menu (Ctrl+B)' : 'Collapse the menu (Ctrl+B)'} onClick={toggle} className="size-7">
          {narrow ? <PanelLeftOpen className="size-4" aria-hidden /> : <PanelLeftClose className="size-4" aria-hidden />}
        </IconButton>
      )} />
    </aside>
  )
}

/** Phones: the same menu over the page. Closes on a choice, a tap outside, or Esc. */
export function SidebarDrawer({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
      <button type="button" aria-label="Close the menu" className="absolute inset-0 animate-fade-in bg-ink/30" onClick={onClose} />
      <aside className="relative flex h-full w-[min(19rem,85vw)] animate-slide-in flex-col bg-sidebar shadow-pop">
        <Menu narrow={false} corner={<IconButton label="Close the menu" onClick={onClose} className="size-10"><X className="size-5" /></IconButton>} />
      </aside>
    </div>
  )
}
