import { ArrowLeft, Download, ExternalLink, FileClock, Mail, MapPin, Phone } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { ApiError } from '@propdocs/shared/api/client'
import type { ListingDetail, PublishedDoc } from '@propdocs/shared/api/types'
import { formatBytes, formatKnown, formatPlace, formatYear } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Card, DefinitionList } from '@propdocs/shared/ui/Card'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'

import { documentUrl, useListing } from '../api/hooks'
import { useSiteContent } from '../api/site'
import { galleryFor } from '../lib/photos'
import type { SiteContent } from '../api/site'
import { NotFoundPage } from './NotFoundPage'

const CONDITION = ['', 'Poor', 'Fair', 'Average', 'Good', 'Very good']

function DocumentRow({ doc }: { doc: PublishedDoc }) {
  const url = documentUrl(doc.id)
  return (
    <li className="flex items-center gap-4 px-5 py-4">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-copper-soft text-copper-dark">
        <DocTypeIcon docType={doc.doc_type} className="size-5" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="font-medium text-ink">{docTypeLabel(doc.doc_type)}</p>
        <p className="truncate text-sm text-muted">
          PDF · {doc.page_count} page{doc.page_count === 1 ? '' : 's'} · {formatBytes(doc.size_bytes)}
        </p>
      </div>
      <div className="flex gap-2">
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-night px-3 text-sm font-medium text-white hover:bg-night-3"
        >
          <ExternalLink className="size-4" aria-hidden /> View
        </a>
        <a
          href={url}
          download={doc.file_name}
          aria-label={`Download ${docTypeLabel(doc.doc_type)}`}
          className="inline-flex size-9 items-center justify-center rounded-lg text-ink-2 shadow-card-strong ring-inset hover:bg-hover"
        >
          <Download className="size-4" aria-hidden />
        </a>
      </div>
    </li>
  )
}

function Documents({ docs, copy }: { docs: PublishedDoc[]; copy?: SiteContent['property']['documents'] }) {
  return (
    <div data-edit="property.documents">
    <Card className="rounded-2xl">
      <header className="flex items-center justify-between border-b border-line px-6 py-5">
        <div>
          <h2 className="font-display text-xl font-semibold tracking-tight text-ink">Documents</h2>
          <p className="mt-0.5 text-sm text-muted">Brochures, flyers and plans for this building</p>
        </div>
        {docs.length > 0 && <Badge tone="ok" dot>{copy?.verified_badge}</Badge>}
      </header>
      {docs.length === 0 ? (
        <EmptyState
          icon={<FileClock className="size-5" />}
          title={copy?.empty_title ?? ''}
          description={copy?.empty_body ?? ''}
        />
      ) : (
        <ul className="divide-y divide-line">{docs.map((doc) => <DocumentRow key={doc.id} doc={doc} />)}</ul>
      )}
    </Card>
    </div>
  )
}

function Spec({ label, value }: { label: string; value: string }) {
  return (
    <div className="px-6 py-5">
      <p className="text-xs font-medium tracking-wide text-muted uppercase">{label}</p>
      <p className="mt-1.5 font-display text-2xl font-semibold text-ink tabular">{value}</p>
    </div>
  )
}

function Gallery({ seed, title }: { seed: number; title: string }) {
  const [main, ...rest] = galleryFor(seed)
  return (
    <div className="grid gap-3 sm:h-[26rem] sm:grid-cols-[2fr_1fr] sm:grid-rows-2 lg:h-[30rem]">
      <div className="relative overflow-hidden rounded-2xl sm:row-span-2">
        <img src={main} alt={`${title}, representative photo`} className="aspect-[16/10] w-full object-cover sm:aspect-auto sm:h-full" />
        <span className="absolute bottom-3 left-3 rounded-full bg-night/70 px-3 py-1 text-xs font-medium text-white backdrop-blur">
          Representative photography
        </span>
      </div>
      {rest.map((src) => (
        <div key={src} className="hidden overflow-hidden rounded-2xl sm:block">
          <img src={src} alt="" loading="lazy" className="size-full object-cover" />
        </div>
      ))}
    </div>
  )
}

function Loaded({ data }: { data: ListingDetail }) {
  const site = useSiteContent()
  const contact = site?.company.contact
  const leasing = site?.property.leasing
  const p = data.property
  const osm = `https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.long}#map=15/${p.lat}/${p.long}`
  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 lg:py-10">
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-ink">
        <ArrowLeft className="size-4" aria-hidden /> All properties
      </Link>
      <div className="mt-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-copper px-2.5 py-1 text-[11px] font-semibold tracking-wide text-white uppercase">For lease</span>
            <p className="eyebrow text-copper">{p.city} · Industrial</p>
          </div>
          <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl">
            {p.street_number} {p.street_name}
          </h1>
          <p className="mt-2 flex items-center gap-1.5 text-muted">
            <MapPin className="size-4" aria-hidden /> {formatPlace(p)}
          </p>
        </div>
        <Link
          to={`/contact?topic=TOUR&property=${encodeURIComponent(p.property_code)}`}
          className="inline-flex h-12 items-center gap-2 rounded-full bg-night px-6 text-sm font-semibold text-white shadow-card transition hover:bg-night-3"
        >
          <Mail className="size-4" aria-hidden /> Request a tour
        </Link>
      </div>
      <div className="mt-8">
        <Gallery seed={p.id} title={`${p.street_number} ${p.street_name}`} />
      </div>
      <div className="mt-6 grid grid-cols-2 divide-x divide-y divide-line overflow-hidden rounded-2xl bg-surface shadow-card sm:grid-cols-4 sm:divide-y-0">
        <Spec label="Building area" value={formatKnown(p.building_sqft, ' SF')} />
        <Spec label="Lot area" value={formatKnown(p.lot_sqft, ' SF')} />
        <Spec label="Year built" value={formatYear(p.year_built)} />
        <Spec label="Published documents" value={String(data.documents.length)} />
      </div>

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-8">
          <Documents docs={data.documents} copy={site?.property.documents} />
        </div>
        <aside className="space-y-6 lg:sticky lg:top-24 lg:self-start">
          <Card className="rounded-2xl p-6">
            <h2 className="text-sm font-semibold text-ink">Property details</h2>
            <DefinitionList
              className="mt-2"
              items={[
                ['Building area', formatKnown(p.building_sqft, ' SF')],
                ['Lot area', formatKnown(p.lot_sqft, ' SF')],
                ['Year built', formatYear(p.year_built)],
                ['Condition', CONDITION[p.condition] ?? p.condition],
                ['Construction grade', `${p.grade} / 13`],
                ['Property code', <span key="code" className="font-mono text-xs">{p.property_code}</span>],
                ['Parcel (PIN)', <span key="pin" className="font-mono text-xs">{p.pin.startsWith('GEN:') ? '—' : p.pin}</span>],
              ]}
            />
            <a href={osm} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1.5 text-sm font-medium text-copper-dark hover:underline">
              <MapPin className="size-4" aria-hidden /> View on map
            </a>
          </Card>
          <section data-edit="property.leasing" className="rounded-2xl bg-night p-6 text-white shadow-pop">
            <p className="eyebrow text-copper">Leasing</p>
            <h2 className="mt-2 text-lg font-semibold">{leasing?.title}</h2>
            <p className="mt-1.5 text-sm leading-6 text-white/70">
              {leasing?.body} <span className="font-mono text-white/90">{p.property_code}</span>
            </p>
            <div className="mt-5 space-y-2 text-sm">
              <Link to={`/contact?topic=TOUR&property=${encodeURIComponent(p.property_code)}`} className="flex items-center justify-center gap-2 rounded-lg bg-copper px-3 py-2.5 font-semibold hover:bg-copper-dark">
                <Mail className="size-4" aria-hidden /> {leasing?.button}
              </Link>
              <a href={`mailto:${contact?.email ?? ''}?subject=${encodeURIComponent(`Enquiry: ${p.property_code}`)}`} className="flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-white/80 ring-1 ring-white/15 hover:bg-white/10">
                Email {contact?.email}
              </a>
              <p className="flex items-center justify-center gap-2 px-3 py-1 text-white/70">
                <Phone className="size-4" aria-hidden /> {contact?.phone}
              </p>
            </div>
          </section>
        </aside>
      </div>
    </div>
  )
}

export function PropertyPage() {
  const id = Number(useParams().id)
  const query = useListing(id)
  if (query.error instanceof ApiError && query.error.status === 404) return <NotFoundPage />
  if (query.isError) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16">
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      </div>
    )
  }
  if (!query.data) {
    return (
      <div className="mx-auto max-w-7xl space-y-6 px-4 py-12 sm:px-6 lg:px-8">
        <Skeleton className="h-4 w-28" />
        <Skeleton className="h-10 w-96 max-w-full" />
        <Skeleton className="aspect-[16/7] w-full" />
      </div>
    )
  }
  return <Loaded data={query.data} />
}
