import { Lock, Menu, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, Navigate, Outlet, useLocation, useMatches } from 'react-router-dom'

import { IconButton } from '@propdocs/shared/ui/Button'
import { Spinner } from '@propdocs/shared/ui/Feedback'

import { useAccess } from '../api/access'
import { pageGuide, roleLabel } from '../help/knowledge'
import { CommandPalette, openCommandPalette } from './CommandPalette'
import { canOpen, homeFor } from './navigation'
import { Sidebar, SidebarDrawer } from './Sidebar'

interface RouteHandle {
  title?: string
  fullBleed?: boolean
}

function NoAccess({ path, role, home }: { path: string; role: string; home: string }) {
  const guide = pageGuide(path)
  return (
    <div className="mx-auto mt-16 max-w-md rounded-2xl bg-surface p-8 text-center shadow-card">
      <span className="mx-auto flex size-11 items-center justify-center rounded-xl bg-canvas text-subtle shadow-card">
        <Lock className="size-5" aria-hidden />
      </span>
      <h2 className="mt-4 text-lg font-medium text-ink">{guide?.title ?? 'This page'} is not part of your role</h2>
      <p className="mt-2 text-sm text-muted">
        You are signed in as a {roleLabel(role)}.
        {guide && ` It is used by: ${guide.roles.map(roleLabel).join(', ')}.`} Ask an administrator if you need it.
      </p>
      <Link to={home} className="mt-5 inline-block text-sm font-medium text-primary hover:underline">Go to your start page →</Link>
    </div>
  )
}

/** Shows the page only to roles that use it; sends each role from "/" to its own start page. */
function Guarded() {
  const { pathname } = useLocation()
  const { me, ready } = useAccess()
  if (!ready) return <div className="p-10"><Spinner /></div>
  if (me?.second_step) return <Navigate to="/second-step" replace />
  if (me?.sign_in_required && !me.signed_in) return <Navigate to="/signin" replace />
  const role = me?.user?.role
  // A path with no page guide is a redirect or an unknown address, not a page someone lacks the role for.
  if (!role || !pageGuide(pathname) || canOpen(pathname, me)) return <Outlet />
  if (pathname === '/') return <Navigate to={homeFor(me)} replace />
  return <NoAccess path={pathname} role={role} home={homeFor(me)} />
}

/** Phones and small tablets: the menu button, where you are, and search. Wider screens have the sidebar. */
function MobileBar({ title, onMenu }: { title: string; onMenu: () => void }) {
  return (
    <header className="flex h-14 shrink-0 items-center gap-2 bg-surface px-2 shadow-[inset_0_-1px_0_var(--color-line)] lg:hidden">
      <IconButton label="Open the menu" onClick={onMenu} className="size-10"><Menu className="size-5" /></IconButton>
      <img src="/favicon.svg" alt="" className="size-6" />
      <span className="min-w-0 flex-1 truncate text-[15px] font-medium text-ink">{title}</span>
      <IconButton label="Search or jump to a page" onClick={openCommandPalette} className="size-10"><Search className="size-5" /></IconButton>
    </header>
  )
}

export function AppShell() {
  const matches = useMatches()
  const handle = (matches.at(-1)?.handle ?? {}) as RouteHandle
  const title = handle.title ?? 'PropDocs'
  const [menu, setMenu] = useState(false)
  const { pathname } = useLocation()
  useEffect(() => setMenu(false), [pathname])
  useEffect(() => { document.title = `${title} · PropDocs` }, [title])
  return (
    <div className="flex h-dvh bg-sidebar">
      <Sidebar />
      {menu && <SidebarDrawer onClose={() => setMenu(false)} />}
      {/* The page is a raised panel beside the sidebar; on a phone it is the whole screen. */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden bg-canvas lg:my-2 lg:mr-2 lg:rounded-xl lg:shadow-panel">
        <MobileBar title={title} onMenu={() => setMenu(true)} />
        <main className={handle.fullBleed ? 'min-h-0 flex-1' : 'min-h-0 flex-1 overflow-y-auto'}>
          {handle.fullBleed ? (
            <Guarded />
          ) : (
            <div className="mx-auto max-w-[1180px] px-4 py-6 sm:px-8 sm:py-8">
              <Guarded />
            </div>
          )}
        </main>
      </div>
      <CommandPalette />
    </div>
  )
}
