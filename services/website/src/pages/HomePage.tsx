import {
  ArrowRight, BadgeCheck, Building2, FileCheck2, FolderSync, MapPinned, RefreshCw, ScanSearch, SearchX, ShieldCheck,
  UserCheck, Users,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { formatNumber } from '@propdocs/shared/lib/format'
import { Button } from '@propdocs/shared/ui/Button'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SearchInput } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { PropertyVisual } from '@propdocs/shared/ui/PropertyVisual'

import { PAGE_SIZE, useFacets, useListings } from '../api/hooks'
import { useSiteContent } from '../api/site'
import { FilterBar } from '../components/FilterBar'
import { PropertyCard, PropertyCardSkeleton } from '../components/PropertyCard'
import { useListingParams } from '../lib/useListingParams'

const SEARCH_DEBOUNCE_MS = 350
const PILLAR_ICONS = [ShieldCheck, RefreshCw, Users]
const QUICK_MARKETS = 4
const STEPS = [
  { icon: FolderSync, title: 'Collected', body: 'From the shared drives where brokers and asset managers keep them.' },
  { icon: ScanSearch, title: 'Matched', body: 'Each file is read and matched to its building by code, parcel and address.' },
  { icon: UserCheck, title: 'Reviewed', body: 'Anything uncertain goes to a person. Private documents never qualify.' },
  { icon: BadgeCheck, title: 'Published', body: 'Only approved, public document types reach this site.' },
]

const scrollToResults = () => document.getElementById('results')?.scrollIntoView({ behavior: 'smooth' })

function FloatingStat({ icon, value, label, className }: { icon: ReactNode; value: string; label: string; className?: string }) {
  return (
    <div className={`flex items-center gap-3 rounded-xl bg-surface/95 px-4 py-3 shadow-soft backdrop-blur ${className ?? ''}`}>
      <span className="flex size-9 items-center justify-center rounded-lg bg-copper-soft text-copper-dark">{icon}</span>
      <div>
        <p className="text-lg leading-tight font-semibold text-ink tabular">{value}</p>
        <p className="text-xs text-muted">{label}</p>
      </div>
    </div>
  )
}

export function HomePage() {
  const [params, update] = useListingParams()
  const [draft, setDraft] = useState(params.q)
  const facets = useFacets()
  const listings = useListings(params)
  const site = useSiteContent()
  const home = site?.home

  useEffect(() => {
    setDraft(params.q)
  }, [params.q])
  useEffect(() => {
    if (draft === params.q) return
    const timer = window.setTimeout(() => update({ q: draft }), SEARCH_DEBOUNCE_MS)
    return () => window.clearTimeout(timer)
  }, [draft, params.q, update])

  const submit = (event: FormEvent) => {
    event.preventDefault()
    update({ q: draft })
    scrollToResults()
  }

  const data = listings.data
  const topMarkets = [...(facets.data?.cities ?? [])].sort((a, b) => b.count - a.count)
  return (
    <>
      <section className="relative overflow-hidden border-b border-line bg-surface">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(60rem_30rem_at_85%_-10%,var(--color-primary-soft),transparent_60%)]" aria-hidden />
        <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-4 pt-14 pb-16 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:px-8 lg:pt-20 lg:pb-24">
          <div>
            {home ? (
              <>
                <p className="eyebrow text-copper">{home.hero.eyebrow}</p>
                <h1 className="mt-4 font-display text-4xl leading-[1.08] font-semibold tracking-tight text-ink sm:text-5xl lg:text-[3.5rem]">
                  {home.hero.headline}
                </h1>
                <p className="mt-5 max-w-xl text-lg leading-8 text-muted">{home.hero.subhead}</p>
              </>
            ) : (
              <div className="space-y-4" aria-busy>
                <Skeleton className="h-3 w-48" />
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-16 w-4/5" />
              </div>
            )}
            <form onSubmit={submit} className="mt-9 flex max-w-xl flex-col gap-2 rounded-2xl bg-surface p-2 shadow-soft sm:flex-row">
              <SearchInput
                size="lg"
                value={draft}
                onChange={setDraft}
                placeholder={home?.hero.search_placeholder ?? 'Search'}
                aria-label="Search properties"
                className="flex-1 [&_input]:shadow-none"
              />
              <Button type="submit" variant="brand" size="lg" trailing={<ArrowRight className="size-4" />}>
                Search
              </Button>
            </form>
            <div className="mt-5 flex flex-wrap items-center gap-2 text-sm">
              <span className="text-subtle">Popular:</span>
              {topMarkets.slice(0, QUICK_MARKETS).map((c) => (
                <button
                  key={c.city}
                  type="button"
                  onClick={() => {
                    update({ city: c.city })
                    scrollToResults()
                  }}
                  className="rounded-full bg-canvas px-3 py-1 text-ink-2 shadow-card transition hover:text-copper-dark hover:ring-copper/40"
                >
                  {c.city}
                </button>
              ))}
            </div>
          </div>

          <div className="relative hidden lg:block">
            <div className="overflow-hidden rounded-3xl shadow-pop">
              <PropertyVisual seed={7} className="aspect-[5/4] w-full" />
            </div>
            <FloatingStat
              className="absolute -left-8 top-10"
              icon={<Building2 className="size-5" />}
              value={facets.data ? formatNumber(facets.data.properties) : '—'}
              label="Listed buildings"
            />
            <FloatingStat
              className="absolute -right-6 top-1/2"
              icon={<MapPinned className="size-5" />}
              value={facets.data ? String(facets.data.cities.length) : '—'}
              label="Puget Sound markets"
            />
            <FloatingStat
              className="absolute bottom-8 left-10"
              icon={<FileCheck2 className="size-5" />}
              value={facets.data ? formatNumber(facets.data.published_documents) : '—'}
              label="Verified documents"
            />
          </div>
        </div>
      </section>

      <section id="results" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-14 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="eyebrow text-copper">Availability</p>
            <h2 className="mt-2 font-display text-3xl font-semibold tracking-tight text-ink">Available properties</h2>
            <p className="mt-1.5 text-sm text-muted" aria-live="polite">
              {data ? `${formatNumber(data.total)} ${data.total === 1 ? 'property matches' : 'properties match'} your search` : 'Loading properties…'}
            </p>
          </div>
        </div>
        <FilterBar params={params} facets={facets.data} onChange={update} />

        <div className="mt-6">
          {listings.isError ? (
            <ErrorState error={listings.error} onRetry={() => listings.refetch()} />
          ) : !data ? (
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 6 }, (_, i) => <PropertyCardSkeleton key={i} />)}
            </div>
          ) : data.items.length === 0 ? (
            <EmptyState
              icon={<SearchX className="size-5" />}
              title="No properties match these filters"
              description="Try a broader market, a different size band, or clear the search."
              action={<Button onClick={() => update({ q: '', city: '', size: 'any', docs: 'all' })}>Clear filters</Button>}
              className="rounded-2xl bg-surface shadow-card"
            />
          ) : (
            <div className={listings.isFetching ? 'opacity-70 transition-opacity' : 'transition-opacity'}>
              <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                {data.items.map((listing) => <PropertyCard key={listing.id} listing={listing} />)}
              </div>
              <Pagination
                className="mt-10"
                page={params.page}
                pageSize={PAGE_SIZE}
                total={data.total}
                onPage={(page) => {
                  update({ page })
                  scrollToResults()
                }}
              />
            </div>
          )}
        </div>
      </section>

      <section id="approach" className="scroll-mt-20 border-y border-line bg-surface">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="grid gap-12 lg:grid-cols-[1fr_1.4fr]">
            <div>
              <p className="eyebrow text-copper">Our approach</p>
              <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl">{home?.pillars.title}</h2>
            </div>
            <div className="grid gap-5 sm:grid-cols-3">
              {home?.pillars.items.map((item, i) => {
                const Icon = PILLAR_ICONS[i % PILLAR_ICONS.length]
                return (
                  <div key={item.title} className="rounded-2xl bg-canvas p-6 shadow-card">
                    <span className="flex size-10 items-center justify-center rounded-xl bg-surface text-copper shadow-card">
                      <Icon className="size-5" aria-hidden />
                    </span>
                    <h3 className="mt-5 font-semibold text-ink">{item.title}</h3>
                    <p className="mt-2 text-sm leading-6 text-muted">{item.body}</p>
                  </div>
                )
              })}
            </div>
          </div>
          <ol className="mt-14 grid gap-px overflow-hidden rounded-2xl bg-line shadow-card sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((step, i) => (
              <li key={step.title} className="bg-surface p-6">
                <div className="flex items-center gap-3">
                  <span className="font-mono text-xs font-semibold text-subtle">0{i + 1}</span>
                  <step.icon className="size-5 text-primary" aria-hidden />
                  <span className="font-semibold text-ink">{step.title}</span>
                </div>
                <p className="mt-3 text-sm leading-6 text-muted">{step.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="markets" className="scroll-mt-20">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="eyebrow text-copper">Markets</p>
              <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-ink">{home?.markets.title}</h2>
              <p className="mt-2 max-w-2xl text-muted">{home?.markets.intro}</p>
            </div>
          </div>
          <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {topMarkets.map((c) => (
              <button
                key={c.city}
                type="button"
                onClick={() => {
                  update({ city: c.city })
                  scrollToResults()
                }}
                className="group rounded-xl bg-surface p-4 text-left shadow-card transition hover:-translate-y-0.5 hover:shadow-soft hover:ring-copper/40"
              >
                <p className="font-medium text-ink group-hover:text-copper-dark">{c.city}</p>
                <p className="mt-1 text-xs text-muted tabular">{c.count} {c.count === 1 ? 'building' : 'buildings'}</p>
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="px-4 pb-20 sm:px-6 lg:px-8">
        <div className="relative mx-auto max-w-7xl overflow-hidden rounded-3xl bg-night px-8 py-14 sm:px-14">
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(40rem_20rem_at_100%_0%,rgb(192_97_43/0.35),transparent_60%)]" aria-hidden />
          <div className="relative flex flex-col items-start justify-between gap-8 lg:flex-row lg:items-center">
            <div className="max-w-2xl">
              <h2 className="font-display text-3xl font-semibold tracking-tight text-white">{home?.cta.title}</h2>
              <p className="mt-3 leading-7 text-white/70">{home?.cta.body}</p>
            </div>
            <Link
              to="/#contact"
              className="inline-flex h-12 shrink-0 items-center gap-2 rounded-lg bg-copper px-6 font-semibold text-white shadow-card transition hover:bg-copper-dark"
            >
              {home?.cta.button} <ArrowRight className="size-4" aria-hidden />
            </Link>
          </div>
        </div>
      </section>
    </>
  )
}
