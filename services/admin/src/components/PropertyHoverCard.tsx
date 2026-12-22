import { ArrowRight } from 'lucide-react'
import { useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { formatKnown, formatPlace, formatYear } from '@propdocs/shared/lib/format'
import { photoFor } from '@propdocs/shared/lib/photos'
import { Skeleton } from '@propdocs/shared/ui/Feedback'

import { useProperty } from '../api/properties'

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'
const CONDITIONS = ['Poor', 'Fair', 'Average', 'Good', 'Very good']

export const propertyPhoto = (id: number) => `${WEBSITE_URL}${photoFor(id)}`

/** Small photo of a property, the same one the website shows for it. */
export function PropertyThumb({ id, className = 'size-9' }: { id: number; className?: string }) {
  return <img src={propertyPhoto(id)} alt="" loading="lazy" className={`${className} shrink-0 rounded-lg bg-canvas object-cover`} />
}

function Card({ id, withLink }: { id: number; withLink: boolean }) {
  const property = useProperty(id)
  const p = property.data
  return (
    <div className="w-72 overflow-hidden rounded-xl bg-surface text-left shadow-pop ring-1 ring-line">
      <img src={propertyPhoto(id)} alt="" className="aspect-[16/9] w-full bg-canvas object-cover" />
      <div className="p-3">
        {!p ? <Skeleton className="h-10" /> : (
          <>
            <p className="text-sm font-medium text-ink">{p.street_number} {p.street_name}</p>
            <p className="text-xs text-muted">{formatPlace(p)} · <span className="font-mono">{p.property_code}</span></p>
            <dl className="mt-2 grid grid-cols-3 gap-2 text-xs">
              <div><dt className="text-subtle">Building</dt><dd className="text-ink-2 tabular">{formatKnown(p.building_sqft, ' sf')}</dd></div>
              <div><dt className="text-subtle">Built</dt><dd className="text-ink-2 tabular">{formatYear(p.year_built)}</dd></div>
              <div><dt className="text-subtle">Condition</dt><dd className="text-ink-2">{CONDITIONS[p.condition - 1] ?? p.condition}</dd></div>
            </dl>
            {p.is_listed === false && <p className="mt-2 text-xs text-warn">Hidden from the website</p>}
            {withLink && (
              <Link to={`/properties?property=${id}`} className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
                Open property <ArrowRight className="size-3" aria-hidden />
              </Link>
            )}
          </>
        )}
        <p className="mt-2 text-[11px] text-subtle">Illustrative photo</p>
      </div>
    </div>
  )
}

/**
 * Shows a property's photo and key facts when the pointer rests on ``children`` (or it gets keyboard focus).
 * The details load only when the card opens. Set ``withLink`` false inside another button or link.
 */
export function PropertyHoverCard({ id, children, withLink = true }: { id: number; children: ReactNode; withLink?: boolean }) {
  const [at, setAt] = useState<{ left: number; top: number } | null>(null)
  const anchor = useRef<HTMLSpanElement>(null)
  const timer = useRef<number | undefined>(undefined)
  const show = () => {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => {
      const box = anchor.current?.getBoundingClientRect()
      if (!box) return
      // Below the name, kept inside the window; above it when there is no room underneath.
      const left = Math.min(box.left, window.innerWidth - 300)
      const top = box.bottom + 330 > window.innerHeight ? Math.max(box.top - 330, 8) : box.bottom + 6
      setAt({ left, top })
    }, 250)
  }
  const hide = () => { window.clearTimeout(timer.current); timer.current = window.setTimeout(() => setAt(null), 150) }
  return (
    <span ref={anchor} className="inline-flex min-w-0" onMouseEnter={show} onMouseLeave={hide} onFocus={show} onBlur={hide}>
      {children}
      {at && createPortal(
        <div className="fixed z-[60] animate-fade-in" style={at} onMouseEnter={show} onMouseLeave={hide}>
          <Card id={id} withLink={withLink} />
        </div>,
        document.body,
      )}
    </span>
  )
}
