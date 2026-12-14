import { Building2 } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@propdocs/shared/ui/Button'
import { Spinner } from '@propdocs/shared/ui/Feedback'
import { SearchInput } from '@propdocs/shared/ui/Form'

import { usePropertySearch } from '../api/hooks'

export function PropertyPicker({ onPick, busy }: { onPick: (propertyId: number) => void; busy: boolean }) {
  const [q, setQ] = useState('')
  const { data, isFetching } = usePropertySearch(q)
  return (
    <div className="rounded-lg bg-canvas p-3 shadow-card">
      <SearchInput value={q} onChange={setQ} placeholder="Code, parcel, street, city or ZIP" autoFocus aria-label="Find property" />
      <div className="mt-2 max-h-56 overflow-y-auto">
        {q.trim().length < 2 ? (
          <p className="px-1 py-2 text-xs text-muted">Type at least two characters.</p>
        ) : isFetching && !data ? (
          <Spinner className="px-1 py-2" />
        ) : data && data.length === 0 ? (
          <p className="px-1 py-2 text-xs text-muted">No property matches “{q}”.</p>
        ) : (
          <ul className="divide-y divide-line">
            {data?.map((p) => (
              <li key={p.id} className="flex items-center gap-3 py-2">
                <Building2 className="size-4 shrink-0 text-subtle" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-ink">{p.full_address}</p>
                  <p className="font-mono text-[11px] text-muted">
                    {p.property_code} · PIN {p.pin}
                  </p>
                </div>
                <Button size="xs" variant="primary" disabled={busy} onClick={() => onPick(p.id)}>
                  Assign
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
