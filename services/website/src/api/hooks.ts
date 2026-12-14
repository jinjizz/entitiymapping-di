import { apiFetch, toQuery } from '@propdocs/shared/api/client'
import type { ListingCard, ListingDetail, ListingFacets, ListingSort, Page } from '@propdocs/shared/api/types'
import { keepPreviousData, useQuery } from '@tanstack/react-query'

export interface ListingParams {
  q: string
  city: string
  size: string
  docs: 'all' | 'with' | 'without'
  sort: ListingSort
  page: number
}

export const PAGE_SIZE = 12

export const SIZE_BANDS: Record<string, { label: string; min?: number; max?: number }> = {
  any: { label: 'Any size' },
  s: { label: 'Under 2,000 SF', max: 1999 },
  m: { label: '2,000 – 3,500 SF', min: 2000, max: 3500 },
  l: { label: '3,500 – 5,000 SF', min: 3501, max: 5000 },
  xl: { label: '5,000 SF and up', min: 5001 },
}

export function useListings(params: ListingParams) {
  const band = SIZE_BANDS[params.size] ?? SIZE_BANDS.any
  const query = toQuery({
    q: params.q.trim() || undefined,
    city: params.city || undefined,
    min_sqft: band.min,
    max_sqft: band.max,
    has_docs: params.docs === 'all' ? undefined : params.docs === 'with',
    sort: params.sort,
    page: params.page,
    page_size: PAGE_SIZE,
  })
  return useQuery({
    queryKey: ['listings', query],
    queryFn: () => apiFetch<Page<ListingCard>>(`/api/listings/properties${query}`),
    placeholderData: keepPreviousData,
  })
}

export function useFacets() {
  return useQuery({
    queryKey: ['facets'],
    queryFn: () => apiFetch<ListingFacets>('/api/listings/facets'),
    staleTime: 60_000,
  })
}

export function useListing(id: number) {
  return useQuery({
    queryKey: ['listing', id],
    queryFn: () => apiFetch<ListingDetail>(`/api/listings/properties/${id}`),
    enabled: Number.isFinite(id),
    retry: (count, error) => !(error instanceof Error && 'status' in error && error.status === 404) && count < 2,
  })
}

export const documentUrl = (id: number): string => `/api/listings/documents/${id}/file`
