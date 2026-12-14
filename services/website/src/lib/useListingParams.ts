import type { ListingSort } from '@propdocs/shared/api/types'
import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'

import type { ListingParams } from '../api/hooks'

const SORTS: ListingSort[] = ['RELEVANCE', 'SIZE_DESC', 'SIZE_ASC', 'DOCS_DESC', 'NEWEST']

/** Search state lives in the URL, so results are shareable and survive refresh and back navigation. */
export function useListingParams(): [ListingParams, (patch: Partial<ListingParams>) => void] {
  const [search, setSearch] = useSearchParams()

  const params = useMemo<ListingParams>(() => {
    const docs = search.get('docs')
    const sort = search.get('sort') as ListingSort | null
    return {
      q: search.get('q') ?? '',
      city: search.get('city') ?? '',
      size: search.get('size') ?? 'any',
      docs: docs === 'with' || docs === 'without' ? docs : 'all',
      sort: sort && SORTS.includes(sort) ? sort : 'RELEVANCE',
      page: Math.max(1, Number(search.get('page') ?? 1) || 1),
    }
  }, [search])

  const update = useCallback(
    (patch: Partial<ListingParams>) => {
      const next = { ...params, ...patch, page: patch.page ?? 1 }
      const entries: [string, string][] = []
      if (next.q) entries.push(['q', next.q])
      if (next.city) entries.push(['city', next.city])
      if (next.size !== 'any') entries.push(['size', next.size])
      if (next.docs !== 'all') entries.push(['docs', next.docs])
      if (next.sort !== 'RELEVANCE') entries.push(['sort', next.sort])
      if (next.page > 1) entries.push(['page', String(next.page)])
      setSearch(new URLSearchParams(entries), { replace: patch.page === undefined })
    },
    [params, setSearch],
  )

  return [params, update]
}
