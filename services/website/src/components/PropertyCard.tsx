import { FileText, MapPin } from 'lucide-react'
import { Link } from 'react-router-dom'

import type { ListingCard } from '@propdocs/shared/api/types'
import { formatNumber } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Skeleton } from '@propdocs/shared/ui/Feedback'
import { PropertyVisual } from '@propdocs/shared/ui/PropertyVisual'

export function PropertyCard({ listing }: { listing: ListingCard }) {
  const hasDocs = listing.published_documents > 0
  return (
    <Link
      to={`/properties/${listing.id}`}
      className="group flex flex-col overflow-hidden rounded-2xl bg-surface shadow-card transition duration-300 hover:-translate-y-1 hover:shadow-pop hover:ring-line-strong"
    >
      <div className="relative aspect-[16/9] overflow-hidden">
        <PropertyVisual seed={listing.id} className="size-full transition duration-500 group-hover:scale-[1.03]" />
        <div className="absolute top-3 left-3">
          {hasDocs ? (
            <Badge tone="ok" dot className="bg-surface/95 backdrop-blur">
              {listing.published_documents} document{listing.published_documents === 1 ? '' : 's'}
            </Badge>
          ) : (
            <Badge className="bg-surface/90 backdrop-blur">Documents on request</Badge>
          )}
        </div>
      </div>
      <div className="flex flex-1 flex-col p-5">
        <p className="eyebrow text-subtle">{listing.city} · Industrial</p>
        <h3 className="mt-1.5 text-lg font-semibold text-ink group-hover:text-copper-dark">
          {listing.street_number} {listing.street_name}
        </h3>
        <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
          <MapPin className="size-3.5" aria-hidden />
          {listing.city}, WA {listing.zipcode}
        </p>
        <dl className="mt-5 grid grid-cols-3 gap-3 border-t border-line pt-4 text-sm">
          <div>
            <dt className="text-xs text-muted">Building</dt>
            <dd className="mt-0.5 font-semibold text-ink tabular">{formatNumber(listing.building_sqft)} SF</dd>
          </div>
          <div>
            <dt className="text-xs text-muted">Lot</dt>
            <dd className="mt-0.5 font-semibold text-ink tabular">{formatNumber(listing.lot_sqft)} SF</dd>
          </div>
          <div>
            <dt className="text-xs text-muted">Built</dt>
            <dd className="mt-0.5 font-semibold text-ink tabular">{listing.year_built}</dd>
          </div>
        </dl>
        <p className="mt-4 flex items-center gap-1.5 font-mono text-xs text-subtle">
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
      <Skeleton className="aspect-[16/9] rounded-none" />
      <div className="space-y-3 p-5">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-5 w-3/4" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="mt-6 h-10 w-full" />
      </div>
    </div>
  )
}
