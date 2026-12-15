import { ArrowRight, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { formatNumber } from '@propdocs/shared/lib/format'
import { Skeleton } from '@propdocs/shared/ui/Feedback'

import { useFacets } from '../api/hooks'
import { useFill, useSiteContent } from '../api/site'
import { photoFor } from '../lib/photos'
import { editable } from '../lib/preview'

/** Every market with its number of buildings; each opens the property search filtered to it. */
export function MarketsPage() {
  const facets = useFacets()
  const home = useSiteContent()?.home
  const fill = useFill()
  const [query, setQuery] = useState('')
  const markets = useMemo(() => {
    const all = [...(facets.data?.cities ?? [])].sort((a, b) => b.count - a.count)
    const q = query.trim().toLowerCase()
    return q ? all.filter((m) => m.city.toLowerCase().includes(q)) : all
  }, [facets.data, query])

  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div data-edit="home.markets" className="max-w-2xl">
        <p className="eyebrow text-copper">Markets</p>
        <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-ink"><span {...editable('title', home?.markets.title)}>{home?.markets.title ?? 'Where we operate'}</span></h1>
        <p className="mt-3 text-lg leading-8 text-muted"><span {...editable('intro', home?.markets.intro)}>{fill(home?.markets.intro)}</span></p>
      </div>
      <label className="relative mt-8 block max-w-sm">
        <Search className="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-subtle" aria-hidden />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Find a market"
          aria-label="Find a market"
          className="h-11 w-full rounded-full bg-surface pr-4 pl-11 text-sm text-ink shadow-card outline-none focus:ring-2 focus:ring-primary"
        />
      </label>
      <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {!facets.data && Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="aspect-[16/10] rounded-2xl" />)}
        {markets.map((m, i) => (
          <Link
            key={m.city}
            to={`/?city=${encodeURIComponent(m.city)}#results`}
            className="group relative isolate flex aspect-[16/10] flex-col justify-end overflow-hidden rounded-2xl p-6 shadow-card"
          >
            <img src={photoFor(i, 2)} alt="" loading="lazy" className="absolute inset-0 -z-10 size-full object-cover transition duration-700 group-hover:scale-105" />
            <div className="absolute inset-0 -z-10 bg-gradient-to-t from-night/90 via-night/30 to-transparent" aria-hidden />
            <p className="font-display text-2xl font-semibold text-white">{m.city}</p>
            <p className="mt-1 flex items-center gap-1.5 text-sm text-white/75 tabular">
              {formatNumber(m.count)} {m.count === 1 ? 'building' : 'buildings'}
              <ArrowRight className="size-4 transition group-hover:translate-x-1" aria-hidden />
            </p>
          </Link>
        ))}
      </div>
      {facets.data && markets.length === 0 && <p className="mt-8 text-muted">No market matches “{query}”.</p>}
    </div>
  )
}
