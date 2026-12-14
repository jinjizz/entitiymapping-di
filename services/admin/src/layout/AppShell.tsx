import { Outlet, useMatches } from 'react-router-dom'

import { CommandPalette } from './CommandPalette'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

interface RouteHandle {
  title?: string
  fullBleed?: boolean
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
            <Outlet />
          ) : (
            <div className="mx-auto max-w-[1400px] px-6 py-6">
              <Outlet />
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
