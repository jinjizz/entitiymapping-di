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

import { PAGE_SIZE, useFacets, useListings } from '../api/hooks'
import { useFill, useSiteContent } from '../api/site'
import { FilterBar } from '../components/FilterBar'
import { PropertyCard, PropertyCardSkeleton } from '../components/PropertyCard'
import { PHOTOS, photoFor } from '../lib/photos'
import { editable } from '../lib/preview'
import { useListingParams } from '../lib/useListingParams'

const SEARCH_DEBOUNCE_MS = 350
const PILLAR_ICONS = [ShieldCheck, RefreshCw, Users]
const QUICK_MARKETS = 4
const MARKET_TILES = 6
const STEP_ICONS = [FolderSync, ScanSearch, UserCheck, BadgeCheck]

const scrollToResults = () => document.getElementById('results')?.scrollIntoView({ behavior: 'smooth' })

function HeroStat({ icon, value, label }: { icon: ReactNode; value: string; label: string }) {
  return (
    <div className="flex items-center gap-3 px-5 py-4">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-white/10 text-copper ring-1 ring-white/15">{icon}</span>
      <div>
        <p className="text-xl leading-tight font-semibold text-white tabular">{value}</p>
        <p className="text-xs text-white/65">{label}</p>
      </div>
    </div>
  )
}

function SectionHeading({ eyebrow, title, intro, align = 'left', titleField = false, introRaw }: {
  eyebrow: string; title?: string; intro?: string; align?: 'left' | 'center'; titleField?: boolean; introRaw?: string
}) {
  return (
    <div className={align === 'center' ? 'mx-auto max-w-2xl text-center' : 'max-w-2xl'}>
      <p className="eyebrow text-copper">{eyebrow}</p>
      <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl" {...(titleField ? editable('title', title) : {})}>{title}</h2>
      {intro && <p className="mt-3 text-lg leading-8 text-muted" {...(introRaw !== undefined ? editable('intro', introRaw) : {})}>{intro}</p>}
    </div>
  )
}

export function HomePage() {
  const [params, update] = useListingParams()
  const [draft, setDraft] = useState(params.q)
  const facets = useFacets()
  const listings = useListings(params)
  const site = useSiteContent()
  const fill = useFill()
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
      <section data-edit="home.hero" className="relative isolate -mt-px overflow-hidden bg-night">
        <img src={home?.hero.image || PHOTOS.HERO} alt="" className="absolute inset-0 -z-10 size-full object-cover" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-night via-night/80 to-night/20" aria-hidden />
        <div className="absolute inset-x-0 bottom-0 -z-10 h-40 bg-gradient-to-t from-night/90 to-transparent" aria-hidden />
        <div className="mx-auto max-w-7xl px-4 pt-20 pb-10 sm:px-6 lg:px-8 lg:pt-28">
          <div className="max-w-2xl">
            {home ? (
              <>
                <p className="eyebrow inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-white/90 ring-1 ring-white/15 backdrop-blur">
                  <span className="size-1.5 rounded-full bg-copper" aria-hidden /> <span {...editable('eyebrow', home.hero.eyebrow)}>{home.hero.eyebrow}</span>
                </p>
                <h1 className="mt-6 font-display text-4xl leading-[1.05] font-semibold tracking-tight text-white sm:text-5xl lg:text-6xl">
                  <span {...editable('headline', home.hero.headline)}>{home.hero.headline}</span>
                </h1>
                <p className="mt-5 max-w-xl text-lg leading-8 text-white/75"><span {...editable('subhead', home.hero.subhead)}>{fill(home.hero.subhead)}</span></p>
              </>
            ) : (
              <div className="space-y-4" aria-busy>
                <Skeleton className="h-3 w-48 opacity-30" />
                <Skeleton className="h-14 w-full opacity-30" />
                <Skeleton className="h-16 w-4/5 opacity-30" />
              </div>
            )}
            <form onSubmit={submit} className="mt-9 flex flex-col gap-2 rounded-2xl bg-surface p-2 shadow-pop sm:flex-row">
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
              <span className="text-white/60">Popular:</span>
              {topMarkets.slice(0, QUICK_MARKETS).map((c) => (
                <button
                  key={c.city}
                  type="button"
                  onClick={() => {
                    update({ city: c.city })
                    scrollToResults()
                  }}
                  className="rounded-full bg-white/10 px-3 py-1 text-white/90 ring-1 ring-white/20 backdrop-blur transition hover:bg-white hover:text-ink"
                >
                  {c.city}
                </button>
              ))}
            </div>
          </div>
          <div className="mt-16 grid divide-y divide-white/10 rounded-2xl bg-white/5 ring-1 ring-white/10 backdrop-blur-md sm:grid-cols-3 sm:divide-x sm:divide-y-0">
            <HeroStat
              icon={<Building2 className="size-5" />}
              value={facets.data ? formatNumber(facets.data.properties) : '—'}
              label="Listed buildings"
            />
            <HeroStat
              icon={<MapPinned className="size-5" />}
              value={facets.data ? String(facets.data.cities.length) : '—'}
              label="Puget Sound markets"
            />
            <HeroStat
              icon={<FileCheck2 className="size-5" />}
              value={facets.data ? formatNumber(facets.data.published_documents) : '—'}
              label="Verified documents"
            />
          </div>
        </div>
      </section>

      <section id="results" className="mx-auto max-w-7xl scroll-mt-24 px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="eyebrow text-copper">Availability</p>
            <h2 className="mt-2 font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl">Available properties</h2>
            <p className="mt-2 text-sm text-muted" aria-live="polite">
              {data ? `${formatNumber(data.total)} ${data.total === 1 ? 'property matches' : 'properties match'} your search` : 'Loading properties…'}
            </p>
          </div>
        </div>
        <FilterBar params={params} facets={facets.data} onChange={update} />

        <div className="mt-8">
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
                className="mt-12"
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

      <section id="approach" className="scroll-mt-20 bg-surface">
        <div className="mx-auto max-w-7xl px-4 py-24 sm:px-6 lg:px-8">
          <div data-edit="home.pillars" className="grid items-center gap-14 lg:grid-cols-2">
            <div className="relative">
              <div className="overflow-hidden rounded-3xl shadow-pop">
                <img src={home?.pillars.image || PHOTOS.INTERIOR} alt="" loading="lazy" className="aspect-[4/3] w-full object-cover" />
              </div>
              <div className="absolute -right-4 -bottom-6 hidden max-w-60 rounded-2xl bg-night p-5 text-white shadow-pop sm:block">
                <BadgeCheck className="size-6 text-copper" aria-hidden />
                <p className="mt-3 text-sm leading-6 text-white/80"><span {...editable('badge', home?.pillars.badge)}>{fill(home?.pillars.badge)}</span></p>
              </div>
            </div>
            <div>
              <SectionHeading eyebrow="Our approach" title={home?.pillars.title} titleField />
              <ul className="mt-10 space-y-6">
                {home?.pillars.items.map((item, i) => {
                  const Icon = PILLAR_ICONS[i % PILLAR_ICONS.length]
                  return (
                    <li key={item.title} className="flex gap-4">
                      <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-copper-soft text-copper-dark">
                        <Icon className="size-5" aria-hidden />
                      </span>
                      <div>
                        <h3 className="font-semibold text-ink"><span {...editable(`items.${i}.title`, item.title)}>{item.title}</span></h3>
                        <p className="mt-1 text-sm leading-6 text-muted"><span {...editable(`items.${i}.body`, item.body)}>{fill(item.body)}</span></p>
                      </div>
                    </li>
                  )
                })}
              </ul>
            </div>
          </div>
          <ol data-edit="home.steps" className="mt-20 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {home?.steps.items.map((step, i) => {
              const Icon = STEP_ICONS[i % STEP_ICONS.length]
              return (
                <li key={`${i}-${step.title}`} className="relative rounded-2xl bg-canvas p-6 shadow-card">
                  <span className="font-display text-4xl font-semibold text-line-strong tabular">0{i + 1}</span>
                  <div className="mt-4 flex items-center gap-2">
                    <Icon className="size-5 text-copper" aria-hidden />
                    <span className="font-semibold text-ink"><span {...editable(`items.${i}.title`, step.title)}>{step.title}</span></span>
                  </div>
                  <p className="mt-2 text-sm leading-6 text-muted"><span {...editable(`items.${i}.body`, step.body)}>{fill(step.body)}</span></p>
                </li>
              )
            })}
          </ol>
        </div>
      </section>

      <section id="markets" className="scroll-mt-20">
        <div className="mx-auto max-w-7xl px-4 py-24 sm:px-6 lg:px-8">
          <div data-edit="home.markets">
            <SectionHeading eyebrow="Markets" title={home?.markets.title} intro={fill(home?.markets.intro)} titleField introRaw={home?.markets.intro} />
          </div>
          <div className="mt-10 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {topMarkets.slice(0, MARKET_TILES).map((c, i) => (
              <button
                key={c.city}
                type="button"
                onClick={() => {
                  update({ city: c.city })
                  scrollToResults()
                }}
                className="group relative isolate flex aspect-[16/10] flex-col justify-end overflow-hidden rounded-2xl p-6 text-left shadow-card"
              >
                <img src={photoFor(i, 2)} alt="" loading="lazy" className="absolute inset-0 -z-10 size-full object-cover transition duration-700 group-hover:scale-105" />
                <div className="absolute inset-0 -z-10 bg-gradient-to-t from-night/90 via-night/30 to-transparent" aria-hidden />
                <p className="font-display text-2xl font-semibold text-white">{c.city}</p>
                <p className="mt-1 flex items-center gap-1.5 text-sm text-white/75 tabular">
                  {c.count} {c.count === 1 ? 'building' : 'buildings'}
                  <ArrowRight className="size-4 transition group-hover:translate-x-1" aria-hidden />
                </p>
              </button>
            ))}
          </div>
          {topMarkets.length > MARKET_TILES && (
            <div className="mt-6 flex flex-wrap gap-2">
              {topMarkets.slice(MARKET_TILES).map((c) => (
                <button
                  key={c.city}
                  type="button"
                  onClick={() => {
                    update({ city: c.city })
                    scrollToResults()
                  }}
                  className="rounded-full bg-surface px-4 py-2 text-sm font-medium text-ink-2 shadow-card transition hover:text-copper-dark"
                >
                  {c.city} <span className="text-subtle tabular">· {c.count}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="px-4 pb-24 sm:px-6 lg:px-8">
        <div data-edit="home.cta" className="relative isolate mx-auto max-w-7xl overflow-hidden rounded-3xl bg-night px-8 py-16 sm:px-14">
          <img src={home?.cta.image || PHOTOS.CTA} alt="" loading="lazy" className="absolute inset-0 -z-10 size-full object-cover opacity-40" />
          <div className="absolute inset-0 -z-10 bg-gradient-to-r from-night via-night/85 to-night/40" aria-hidden />
          <div className="flex flex-col items-start justify-between gap-8 lg:flex-row lg:items-center">
            <div className="max-w-2xl">
              <h2 className="font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl"><span {...editable('title', home?.cta.title)}>{home?.cta.title}</span></h2>
              <p className="mt-3 text-lg leading-8 text-white/75"><span {...editable('body', home?.cta.body)}>{fill(home?.cta.body)}</span></p>
            </div>
            <Link
              to="/contact"
              className="inline-flex h-12 shrink-0 items-center gap-2 rounded-full bg-copper px-7 font-semibold text-white shadow-card transition hover:bg-copper-dark"
            >
              {home?.cta.button} <ArrowRight className="size-4" aria-hidden />
            </Link>
          </div>
        </div>
      </section>
    </>
  )
}
