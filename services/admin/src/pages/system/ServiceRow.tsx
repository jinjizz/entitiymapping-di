import { ExternalLink } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { Badge } from '@propdocs/shared/ui/Badge'
import type { Tone } from '@propdocs/shared/ui/Badge'
import { Card, CardHeader } from '@propdocs/shared/ui/Card'

export type Health = 'ok' | 'warn' | 'bad' | 'off' | 'info'

const HEALTH: Record<Health, { tone: Tone; label: string }> = {
  ok: { tone: 'ok', label: 'Working' },
  warn: { tone: 'warn', label: 'Slower than usual' },
  bad: { tone: 'bad', label: 'Not working' },
  off: { tone: 'neutral', label: 'Not set up' },
  info: { tone: 'neutral', label: 'In use' },
}

const LINK = 'inline-flex items-center gap-1 text-[13px] font-medium whitespace-nowrap text-primary hover:underline'

export function ServiceGroup({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <Card className="overflow-hidden">
      <CardHeader title={title} description={hint} />
      <ul className="divide-y divide-line">{children}</ul>
    </Card>
  )
}

/**
 * One service: its logo, what it does here in a sentence, whether it works, and a link to its own screen when it has
 * one. ``detail`` is the one live fact worth reading, such as an error or how many workers are online.
 */
export function ServiceRow({ logo, name, product, usedFor, health, status, detail, href, hrefLabel = 'Open' }: {
  logo: string; name: string; product: string; usedFor: string; health: Health; status?: string; detail?: ReactNode; href?: string; hrefLabel?: string
}) {
  const h = HEALTH[health]
  return (
    <li className="flex items-start gap-3.5 px-4 py-4 sm:px-5">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-surface shadow-tile"><img src={logo} alt="" className="size-6 object-contain" /></span>
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="text-[15px] font-medium text-ink">{name}</span>
          <span className="text-[13px] text-muted">{product}</span>
        </span>
        <span className="mt-0.5 block text-sm leading-5 text-muted">{usedFor}</span>
        {detail && <span className="mt-1 block text-[13px] break-words text-ink-2">{detail}</span>}
      </span>
      <span className="flex shrink-0 flex-col items-end gap-2">
        <Badge tone={h.tone} dot>{status ?? h.label}</Badge>
        {href && (href.startsWith('/') ? <Link to={href} className={LINK}>{hrefLabel}</Link>
          : <a href={href} target="_blank" rel="noreferrer" className={LINK}>{hrefLabel} <ExternalLink className="size-3.5" aria-hidden /></a>)}
      </span>
    </li>
  )
}
