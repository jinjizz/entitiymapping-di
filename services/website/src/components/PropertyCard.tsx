import { ArrowUpRight, CalendarDays, FileText, LandPlot, MapPin, Warehouse } from 'lucide-react'
import { Link } from 'react-router-dom'

import type { ListingCard } from '@propdocs/shared/api/types'
import { formatKnown, formatPlace, formatYear } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Skeleton } from '@propdocs/shared/ui/Feedback'

import { photoFor } from '../lib/photos'

export function PropertyCard({ listing }: { listing: ListingCard }) {
  const hasDocs = listing.published_documents > 0
  return (
    <Link
      to={`/properties/${listing.id}`}
      className="group flex flex-col overflow-hidden rounded-2xl bg-surface shadow-card transition duration-300 hover:-translate-y-1 hover:shadow-pop"
    >
      <div className="relative aspect-[4/3] overflow-hidden bg-night">
        <img
          src={photoFor(listing.id)}
          alt=""
          loading="lazy"
          className="size-full object-cover transition duration-700 group-hover:scale-105"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-night/85 via-night/10 to-transparent" aria-hidden />
        <div className="absolute inset-x-3 top-3 flex items-start justify-between gap-2">
          <span className="rounded-full bg-copper px-2.5 py-1 text-[11px] font-semibold tracking-wide text-white uppercase shadow-card">
            For lease
          </span>
          {hasDocs ? (
            <Badge tone="ok" dot className="bg-surface/95 backdrop-blur">
              {listing.published_documents} document{listing.published_documents === 1 ? '' : 's'}
            </Badge>
          ) : (
            <Badge className="bg-surface/90 backdrop-blur">Documents on request</Badge>
          )}
        </div>
        <div className="absolute inset-x-4 bottom-3 flex items-end justify-between gap-3 text-white">
          <div>
            <p className="text-2xl font-semibold tracking-tight tabular">{formatKnown(listing.building_sqft, " SF")}</p>
            <p className="text-xs text-white/75">Industrial building</p>
          </div>
          <span className="flex size-9 translate-y-1 items-center justify-center rounded-full bg-surface text-ink opacity-0 shadow-card transition duration-300 group-hover:translate-y-0 group-hover:opacity-100">
            <ArrowUpRight className="size-4" aria-hidden />
          </span>
        </div>
      </div>
      <div className="flex flex-1 flex-col p-5">
        <h3 className="text-lg font-semibold text-ink group-hover:text-copper-dark">
          {listing.street_number} {listing.street_name}
        </h3>
        <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
          <MapPin className="size-3.5 text-copper" aria-hidden />
          {formatPlace(listing)}
        </p>
        <dl className="mt-5 grid grid-cols-3 gap-3 border-t border-line pt-4 text-sm">
          <div>
            <dt className="flex items-center gap-1 text-xs text-muted"><Warehouse className="size-3" aria-hidden /> Building</dt>
            <dd className="mt-0.5 font-semibold text-ink tabular">{formatKnown(listing.building_sqft)}</dd>
          </div>
          <div>
            <dt className="flex items-center gap-1 text-xs text-muted"><LandPlot className="size-3" aria-hidden /> Lot</dt>
            <dd className="mt-0.5 font-semibold text-ink tabular">{formatKnown(listing.lot_sqft)}</dd>
          </div>
          <div>
            <dt className="flex items-center gap-1 text-xs text-muted"><CalendarDays className="size-3" aria-hidden /> Built</dt>
            <dd className="mt-0.5 font-semibold text-ink tabular">{formatYear(listing.year_built)}</dd>
          </div>
        </dl>
        <p className="mt-auto flex items-center gap-1.5 pt-4 font-mono text-xs text-subtle">
          <FileText className="size-3" aria-hidden />
          {listing.property_code}
        </p>
      </div>
    </Link>
  )
}

export function PropertyCardSkeleton() {
  return (
    <div className="overflow-hidden rounded-2xl bg-surface shadow-card">
      <Skeleton className="aspect-[4/3] rounded-none" />
      <div className="space-y-3 p-5">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-5 w-3/4" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="mt-6 h-10 w-full" />
      </div>
    </div>
  )
}
