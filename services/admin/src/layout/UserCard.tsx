import { LogIn, LogOut, MonitorSmartphone, ShieldCheck, UserRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'

import { useAccess } from '../api/access'

const ITEM = 'flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm text-ink-2 hover:bg-hover hover:text-ink'

/** Who is signed in and their role; opens what they can do with their own session. Signing out is a POST, so a link
 * prefetch can never sign anyone out. */
export function UserCard({ narrow }: { narrow: boolean }) {
  const { user, ready } = useAccess()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', outside)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', outside); document.removeEventListener('keydown', esc) }
  }, [open])
  if (!ready) return null
  if (!user) {
    return (
      <Link to="/signin" title="Sign in" className="pressable mx-3 mb-3 flex h-10 items-center gap-2.5 rounded-lg bg-surface/70 px-2.5 text-sm text-ink-2 shadow-tile hover:bg-surface lg:h-8">
        <LogIn className="size-4 text-subtle" aria-hidden /> {!narrow && 'Sign in'}
      </Link>
    )
  }
  const name = user.name ?? user.email
  return (
    <div ref={box} className="relative mx-3 mb-3">
      {open && (
        <div role="group" aria-label="Your account" className="absolute bottom-full left-0 z-40 mb-2 w-64 rounded-xl bg-surface p-1.5 shadow-pop ring-1 ring-line">
          <p className="truncate px-2.5 pt-1.5 pb-2 text-xs text-muted">{user.email}</p>
          {user.second_factor
            ? <p className="flex items-center gap-2.5 px-2.5 py-2 text-sm text-muted"><ShieldCheck className="size-4 text-ok" aria-hidden /> Second step is on</p>
            : <Link to="/second-step" className={ITEM}><ShieldCheck className="size-4 text-subtle" aria-hidden /> Add a second step</Link>}
          <form method="post" action="/api/auth/logout?everywhere=true">
            <button type="submit" className={ITEM}><MonitorSmartphone className="size-4 text-subtle" aria-hidden /> Sign out on every device</button>
          </form>
          <form method="post" action="/api/auth/logout">
            <button type="submit" className={ITEM}><LogOut className="size-4 text-subtle" aria-hidden /> Sign out</button>
          </form>
        </div>
      )}
      <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open} title={narrow ? `${name} · ${user.role_label}` : undefined} aria-label={`Your account: ${name}`}
        className={cx('pressable flex w-full cursor-pointer items-center gap-2.5 rounded-xl bg-surface/80 text-left shadow-tile hover:bg-surface', narrow ? 'justify-center p-1.5' : 'p-2')}>
        <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-medium text-white">{name.slice(0, 1).toUpperCase()}</span>
        {!narrow && (
          <>
            <span className="min-w-0 flex-1 leading-tight">
              <span className="block truncate text-sm font-medium text-ink">{name}</span>
              <span className="block truncate text-xs text-muted">{user.role_label}</span>
            </span>
            <UserRound className="mr-1 size-4 shrink-0 text-subtle" aria-hidden />
          </>
        )}
      </button>
    </div>
  )
}
