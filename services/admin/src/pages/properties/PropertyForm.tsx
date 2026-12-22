import { useState } from 'react'
import type { ReactNode } from 'react'

import type { Property } from '@propdocs/shared/api/types'
import { Button } from '@propdocs/shared/ui/Button'
import { Input, Select } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useSaveProperty } from '../../api/properties'
import type { PropertyForm as Fields } from '../../api/properties'

const CONDITIONS = ['Poor', 'Fair', 'Average', 'Good', 'Very good']
const EMPTY: Fields = {
  street_number: '', street_name: '', city: '', state: '', zipcode: '', building_sqft: 0, lot_sqft: 0,
  year_built: new Date().getFullYear(), condition: 3, grade: 7, is_listed: true,
}

function Field({ label, hint, children, wide = false }: { label: string; hint?: string; children: ReactNode; wide?: boolean }) {
  return (
    <label className={wide ? 'col-span-2 block' : 'block'}>
      <span className="mb-1 block text-xs font-medium text-ink-2">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-subtle">{hint}</span>}
    </label>
  )
}

function fromProperty(p: Property): Fields {
  const { street_number, street_name, city, state, zipcode, building_sqft, lot_sqft, year_built, condition, grade } = p
  return { street_number, street_name, city, state: state ?? '', zipcode, building_sqft, lot_sqft, year_built, condition, grade,
    is_listed: p.is_listed ?? true }
}

/** Add a property (no ``property``) or edit one. Saves only what changed, so the change log stays readable. */
export function PropertyForm({ property, onSaved }: { property?: Property; onSaved: (saved: Property) => void }) {
  const start = property ? fromProperty(property) : EMPTY
  const [fields, setFields] = useState<Fields>(start)
  const save = useSaveProperty()
  const toast = useToast()
  const set = <K extends keyof Fields>(key: K, value: Fields[K]) => setFields((f) => ({ ...f, [key]: value }))
  const num = (key: keyof Fields) => (e: { target: { value: string } }) => set(key, Number(e.target.value) as never)
  const changed = (Object.keys(fields) as (keyof Fields)[]).filter((k) => fields[k] !== start[k])

  const submit = () => {
    const payload = property ? Object.fromEntries(changed.map((k) => [k, fields[k]])) : fields
    save.mutate({ id: property?.id ?? null, fields: payload }, {
      onSuccess: (saved) => {
        toast.push('ok', property ? 'Property saved' : 'Property added', saved.full_address)
        onSaved(saved)
      },
      onError: (error) => toast.push('bad', 'Could not save', error instanceof Error ? error.message : undefined),
    })
  }

  return (
    <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); submit() }}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Street number"><Input required value={fields.street_number} onChange={(e) => set('street_number', e.target.value)} /></Field>
        <Field label="Street name"><Input required value={fields.street_name} onChange={(e) => set('street_name', e.target.value)} /></Field>
        <Field label="City"><Input required value={fields.city} onChange={(e) => set('city', e.target.value)} /></Field>
        <Field label="State or region"><Input value={fields.state ?? ''} onChange={(e) => set('state', e.target.value)} /></Field>
        <Field label="Postcode"><Input required pattern="[A-Za-z0-9][A-Za-z0-9 \-]+" value={fields.zipcode} onChange={(e) => set('zipcode', e.target.value)} /></Field>
        <Field label="Building size (sq ft)"><Input type="number" min={0} value={fields.building_sqft} onChange={num('building_sqft')} /></Field>
        <Field label="Lot size (sq ft)"><Input type="number" min={0} value={fields.lot_sqft} onChange={num('lot_sqft')} /></Field>
        <Field label="Year built"><Input type="number" min={1800} max={2100} value={fields.year_built} onChange={num('year_built')} /></Field>
        <Field label="Condition">
          <Select value={fields.condition} onChange={num('condition')}>
            {CONDITIONS.map((c, i) => <option key={c} value={i + 1}>{c}</option>)}
          </Select>
        </Field>
      </div>
      <label className="flex cursor-pointer items-start gap-3 rounded-xl bg-canvas p-3">
        <input type="checkbox" className="mt-0.5 size-4 accent-primary" checked={fields.is_listed} onChange={(e) => set('is_listed', e.target.checked)} />
        <span>
          <span className="block text-sm font-medium text-ink">Show on the website</span>
          <span className="block text-xs text-muted">Turn off to hide the property from visitors and search. Its documents stay attached.</span>
        </span>
      </label>
      <div className="flex items-center justify-end gap-2">
        {property && <span className="mr-auto text-xs text-subtle">{changed.length ? `${changed.length} unsaved change${changed.length > 1 ? 's' : ''}` : 'No changes'}</span>}
        <Button type="submit" variant="primary" loading={save.isPending} disabled={!!property && !changed.length}>
          {property ? 'Save changes' : 'Add property'}
        </Button>
      </div>
    </form>
  )
}
