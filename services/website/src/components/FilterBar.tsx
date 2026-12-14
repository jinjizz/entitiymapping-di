import { SlidersHorizontal } from 'lucide-react'

import type { ListingFacets, ListingSort } from '@propdocs/shared/api/types'
import { Select } from '@propdocs/shared/ui/Form'
import { SegmentedControl } from '@propdocs/shared/ui/Form'

import { SIZE_BANDS } from '../api/hooks'
import type { ListingParams } from '../api/hooks'

const SORT_LABELS: Record<ListingSort, string> = {
  RELEVANCE: 'Best match',
  SIZE_DESC: 'Largest first',
  SIZE_ASC: 'Smallest first',
  DOCS_DESC: 'Most documents',
  NEWEST: 'Newest construction',
}

interface Props {
  params: ListingParams
  facets: ListingFacets | undefined
  onChange: (patch: Partial<ListingParams>) => void
}

export function FilterBar({ params, facets, onChange }: Props) {
  const active = Boolean(params.city || params.size !== 'any' || params.docs !== 'all' || params.q)
  return (
    <div className="flex flex-col gap-3 rounded-xl bg-surface p-3 shadow-card lg:flex-row lg:items-center">
      <div className="flex items-center gap-2 px-1 text-sm font-medium text-ink-2">
        <SlidersHorizontal className="size-4" aria-hidden />
        Filters
      </div>
      <div className="grid flex-1 grid-cols-1 gap-2 sm:grid-cols-3">
        <Select value={params.city} onChange={(e) => onChange({ city: e.target.value })} aria-label="Market">
          <option value="">All markets</option>
          {facets?.cities.map((c) => (
            <option key={c.city} value={c.city}>
              {c.city} ({c.count})
            </option>
          ))}
        </Select>
        <Select value={params.size} onChange={(e) => onChange({ size: e.target.value })} aria-label="Building size">
          {Object.entries(SIZE_BANDS).map(([key, band]) => (
            <option key={key} value={key}>
              {band.label}
            </option>
          ))}
        </Select>
        <Select value={params.sort} onChange={(e) => onChange({ sort: e.target.value as ListingSort })} aria-label="Sort">
          {Object.entries(SORT_LABELS).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </Select>
      </div>
      <SegmentedControl
        value={params.docs}
        onChange={(docs) => onChange({ docs })}
        options={[
          { value: 'all', label: 'All' },
          { value: 'with', label: 'With documents' },
          { value: 'without', label: 'On request' },
        ]}
      />
      {active && (
        <button
          type="button"
          onClick={() => onChange({ q: '', city: '', size: 'any', docs: 'all', sort: 'RELEVANCE' })}
          className="px-2 text-sm font-medium text-copper-dark hover:underline"
        >
          Reset
        </button>
      )}
    </div>
  )
}
