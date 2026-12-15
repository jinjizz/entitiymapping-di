import { ExternalLink } from 'lucide-react'
import type { ReactNode } from 'react'

import { Badge } from '@propdocs/shared/ui/Badge'
import type { Tone } from '@propdocs/shared/ui/Badge'

export type Health = 'ok' | 'warn' | 'bad' | 'off' | 'info'

const HEALTH: Record<Health, { tone: Tone; label: string }> = {
  ok: { tone: 'ok', label: 'Healthy' },
  warn: { tone: 'warn', label: 'Degraded' },
  bad: { tone: 'bad', label: 'Down' },
  off: { tone: 'neutral', label: 'Not set up' },
  info: { tone: 'info', label: 'In use' },
}

/** A service's logo: the vendor's mark from /integrations, or a plain initial for our own services. */
export function Logo({ src, name }: { src?: string; name: string }) {
  return (
    <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-surface shadow-card ring-1 ring-line">
      {src ? <img src={src} alt="" className="size-6 object-contain" /> : <span className="text-sm font-semibold text-primary">{name.slice(0, 1)}</span>}
    </span>
  )
}

/**
 * One service the platform runs on: what it is, what it does here, whether it is healthy, and a link to its own
 * console when it has one. ``facts`` are short label/value pairs read from the live status.
 */
export function ServiceCard({ logo, name, product, usedFor, health, statusLabel, facts, href, hrefLabel }: {
  logo?: string; name: string; product: string; usedFor: string; health: Health; statusLabel?: string
  facts?: [string, ReactNode][]; href?: string; hrefLabel?: string
}) {
  const h = HEALTH[health]
  return (
    <article className="flex flex-col rounded-xl bg-surface p-4 shadow-card ring-1 ring-line">
      <header className="flex items-start gap-3">
        <Logo src={logo} name={name} />
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-medium text-ink">{name}</h3>
          <p className="text-xs text-muted">{product}</p>
        </div>
        <Badge tone={h.tone} dot>{statusLabel ?? h.label}</Badge>
      </header>
      <p className="mt-3 text-[13px] leading-5 text-ink-2">{usedFor}</p>
      {facts && facts.length > 0 && (
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 border-t border-line pt-3 text-xs">
          {facts.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-subtle">{label}</dt>
              <dd className="min-w-0 truncate text-ink-2" title={typeof value === 'string' ? value : undefined}>{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {href && (
        <a href={href} target={href.startsWith('/') ? undefined : '_blank'} rel="noreferrer"
          className="mt-auto inline-flex items-center gap-1 self-start pt-3 text-xs font-medium text-primary hover:underline">
          {hrefLabel ?? 'Open'} {!href.startsWith('/') && <ExternalLink className="size-3" aria-hidden />}
        </a>
      )}
    </article>
  )
}
