import { Lock } from 'lucide-react'
import { Link, Navigate, Outlet, useLocation, useMatches } from 'react-router-dom'

import { Spinner } from '@propdocs/shared/ui/Feedback'

import { useAccess } from '../api/access'
import { pageGuide, roleLabel } from '../help/knowledge'
import { CommandPalette } from './CommandPalette'
import { canOpen, homeFor } from './navigation'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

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
  if (me?.sign_in_required && !me.signed_in) return <Navigate to="/signin" replace />
  const role = me?.user?.role
  // A path with no page guide is a redirect or an unknown address, not a page someone lacks the role for.
  if (!role || !pageGuide(pathname) || canOpen(pathname, me)) return <Outlet />
  if (pathname === '/') return <Navigate to={homeFor(me)} replace />
  return <NoAccess path={pathname} role={role} home={homeFor(me)} />
}

export function AppShell() {
  const matches = useMatches()
  const handle = (matches.at(-1)?.handle ?? {}) as RouteHandle
  return (
    <div className="flex h-full bg-sidebar">
      <Sidebar />
      {/* The page is a raised panel beside the sidebar (an "inset" layout). */}
      <div className="my-2 mr-2 flex min-w-0 flex-1 flex-col overflow-hidden rounded-xl bg-canvas shadow-panel">
        <Topbar title={handle.title ?? 'PropDocs'} />
        <main className={handle.fullBleed ? 'min-h-0 flex-1' : 'min-h-0 flex-1 overflow-y-auto'}>
          {handle.fullBleed ? (
            <Guarded />
          ) : (
            <div className="mx-auto max-w-[1400px] px-6 py-6">
              <Guarded />
            </div>
          )}
        </main>
      </div>
      <CommandPalette />
    </div>
  )
}

export function PageHeader({
  title, description, actions,
}: { title: string; description?: string; actions?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h2 className="text-[22px] leading-tight font-medium tracking-[-0.02em] text-ink">{title}</h2>
        {description && <p className="mt-1 max-w-3xl text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  )
}
