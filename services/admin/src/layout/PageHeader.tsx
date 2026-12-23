import type { ReactNode } from 'react'

import { PageHelp } from '../help/PageHelp'

/** The one title a page has, what the page is for, and its main buttons. The "?" opens the page's guide. */
export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
      <div className="min-w-0 max-w-2xl flex-1 basis-72">
        <div className="flex items-center gap-1.5">
          <h1 className="text-[26px] leading-tight font-medium tracking-[-0.025em] text-ink">{title}</h1>
          <PageHelp />
        </div>
        {description && <p className="mt-1.5 text-[15px] leading-6 text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 sm:pt-0.5">{actions}</div>}
    </div>
  )
}
