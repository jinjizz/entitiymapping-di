import { LogIn, LogOut, Search } from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'

import { cx, formatNumber } from '@propdocs/shared/lib/format'

import { useAccess, useEnquiries } from '../api/access'
import { useMetrics } from '../api/hooks'
import { openCommandPalette } from './CommandPalette'
import { visibleSections } from './navigation'

/* Inset sidebar: it sits on the app's gray, and the active row is a raised white tile (shadow-bevel)
 * rather than a coloured fill, so the page panel stays the brightest thing on screen. */

function BrandMark() {
  return (
    <span className="flex size-7 shrink-0 items-center justify-center rounded-lg bg-surface shadow-tile">
      <svg viewBox="0 0 32 32" className="size-4.5" aria-hidden>
        <path d="M9 6h9.5a7 7 0 0 1 0 14H14v6H9zm5 5v4h4.5a2 2 0 0 0 0-4z" fill="var(--color-primary)" />
      </svg>
    </span>
  )
}

/** Who is signed in, their role, and a real Sign out (a POST, so a link prefetch can never sign anyone out). */
function UserCard() {
  const { user, ready } = useAccess()
  if (!ready) return null
  if (!user) {
    return (
      <Link to="/signin" className="pressable mx-3 mb-3 flex items-center gap-2 rounded-xl bg-surface/70 px-3 py-2.5 text-sm text-ink-2 shadow-tile hover:bg-surface">
        <LogIn className="size-4 text-subtle" aria-hidden /> Sign in
      </Link>
    )
  }
  return (
    <div className="mx-3 mb-3 flex items-center gap-2.5 rounded-xl bg-surface/80 p-2.5 shadow-tile">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-medium text-white">
        {(user.name ?? user.email).slice(0, 1).toUpperCase()}
      </span>
      <span className="min-w-0 flex-1 leading-tight">
        <span className="block truncate text-sm font-medium text-ink">{user.name ?? user.email}</span>
        <span className="block truncate text-[11px] text-muted">{user.role_label}</span>
      </span>
      <form method="post" action="/api/auth/logout">
        <button type="submit" className="pressable flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-muted hover:bg-hover hover:text-ink" title="Sign out">
          <LogOut className="size-3.5" aria-hidden /> Sign out
        </button>
      </form>
    </div>
  )
}

export function Sidebar() {
  const { me, can } = useAccess()
  const metrics = useMetrics(can('documents'))
  const enquiries = useEnquiries('NEW', can('enquiries'))
  const queue = (metrics.data?.by_status.NEEDS_REVIEW ?? 0) + (metrics.data?.by_status.CONFLICT ?? 0)
  const newEnquiries = enquiries.data?.counts.NEW ?? 0
  return (
    <aside className="flex w-64 shrink-0 flex-col text-muted">
      <div className="flex items-center gap-2.5 px-4 pt-4 pb-3">
        <BrandMark />
        <div className="min-w-0 leading-none">
          <p className="text-sm font-medium tracking-[-0.01em] text-ink">PropDocs</p>
          <p className="mt-1 text-[11px] text-subtle">Northgate Industrial</p>
        </div>
      </div>
      <div className="px-3 pb-2">
        <button
          type="button"
          onClick={openCommandPalette}
          className="pressable flex h-8 w-full cursor-pointer items-center gap-2 rounded-lg bg-surface/70 px-2.5 text-sm text-subtle shadow-[0_0_0_1px_rgb(10_16_36/0.06)] hover:bg-surface hover:text-muted"
        >
          <Search className="size-4" aria-hidden />
          <span className="flex-1 text-left">Search or jump to…</span>
          <kbd className="rounded-md bg-sidebar px-1.5 py-0.5 font-sans text-[10px] font-medium text-subtle shadow-tile">Ctrl K</kbd>
        </button>
      </div>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-3" aria-label="Console">
        {visibleSections(me).map((section) => (
          <div key={section.title}>
            <p className="eyebrow mb-2 px-2.5 text-subtle">{section.title}</p>
            <ul className="space-y-0.5">
              {section.items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.to === '/'}
                    className={({ isActive }) =>
                      cx(
                        'group pressable flex h-8 items-center gap-2.5 rounded-lg px-2.5 text-sm leading-none [&:active]:scale-[0.98]',
                        isActive ? 'bg-surface text-ink shadow-bevel' : 'hover:bg-hover hover:text-ink',
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <item.icon
                          className={cx('size-4 shrink-0', isActive ? 'text-ink' : 'text-subtle group-hover:text-ink')}
                          aria-hidden
                        />
                        <span className="flex-1 truncate">{item.label}</span>
                        {item.badge === 'enquiries' && newEnquiries > 0 && (
                          <span className="rounded-full bg-primary-soft px-1.5 py-0.5 text-[11px] leading-none font-medium text-primary tabular">
                            {formatNumber(newEnquiries)}
                          </span>
                        )}
                        {item.badge === 'review' && queue > 0 && (
                          <span className="rounded-full bg-warn-soft px-1.5 py-0.5 text-[11px] leading-none font-medium text-[#b45309] tabular shadow-[inset_0_0_0_0.5px_rgb(217_119_6/0.35)]">
                            {formatNumber(queue)}
                          </span>
                        )}
                      </>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <UserCard />
    </aside>
  )
}
