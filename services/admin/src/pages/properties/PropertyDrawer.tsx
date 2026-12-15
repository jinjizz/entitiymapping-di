import { ExternalLink, FileText, X } from 'lucide-react'
import { useEffect } from 'react'
import type { ReactNode } from 'react'

import type { Property } from '@propdocs/shared/api/types'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button, IconButton } from '@propdocs/shared/ui/Button'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'
import { ErrorState, Skeleton, Spinner } from '@propdocs/shared/ui/Feedback'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAssign } from '../../api/hooks'
import { documentFileUrl, useProperty, usePropertyDocuments, useSuggestedDocuments } from '../../api/properties'
import { AttachDocument } from './AttachDocument'
import { PropertyForm } from './PropertyForm'

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="border-t border-line px-6 py-5">
      <h3 className="text-sm font-medium text-ink">{title}</h3>
      {hint && <p className="mt-0.5 text-xs text-muted">{hint}</p>}
      <div className="mt-3">{children}</div>
    </section>
  )
}

/** Waiting documents the system thinks belong here: one click files them (a person's approval). */
function Suggested({ propertyId }: { propertyId: number }) {
  const suggested = useSuggestedDocuments(propertyId)
  const assign = useAssign()
  const toast = useToast()
  if (!suggested.data?.length) return null
  return (
    <div className="rounded-xl bg-warn-soft/60 p-3">
      <p className="text-xs font-medium text-ink-2">Suggested for this building · waiting for a check</p>
      <ul className="mt-2 space-y-1.5">
        {suggested.data.map((d) => (
          <li key={d.id} className="flex items-center gap-3 rounded-lg bg-surface px-3 py-2 shadow-card">
            <DocTypeIcon docType={d.doc_type} className="size-4 shrink-0 text-muted" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm text-ink">{d.file_name}</p>
              <p className="truncate text-xs text-subtle">{docTypeLabel(d.doc_type)} · {d.source_name}</p>
            </div>
            <a href={documentFileUrl(d.id)} target="_blank" rel="noreferrer" className="text-muted hover:text-primary" aria-label={`Open ${d.file_name}`}>
              <FileText className="size-4" />
            </a>
            <Button size="xs" variant="primary" loading={assign.isPending && assign.variables?.id === d.id}
              onClick={() => assign.mutate({ id: d.id, propertyId }, {
                onSuccess: () => toast.push('ok', 'Document attached', d.file_name),
                onError: (e) => toast.push('bad', 'Could not attach', e instanceof Error ? e.message : undefined),
              })}>
              Attach
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Documents({ propertyId }: { propertyId: number }) {
  const docs = usePropertyDocuments(propertyId)
  if (docs.isError) return <ErrorState error={docs.error} onRetry={() => docs.refetch()} />
  if (!docs.data) return <Skeleton className="h-16" />
  const attached = new Set(docs.data.map((d) => d.id))
  return (
    <div className="space-y-3">
      {docs.data.length === 0 ? (
        <p className="rounded-xl bg-canvas px-4 py-5 text-center text-sm text-muted">No documents yet. Attach one below.</p>
      ) : (
        <ul className="divide-y divide-line rounded-xl bg-surface shadow-card">
          {docs.data.map((d) => (
            <li key={d.id} className="flex items-center gap-3 px-3 py-2.5">
              <DocTypeIcon docType={d.doc_type} className="size-4 shrink-0 text-muted" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm text-ink">{d.file_name}</p>
                <p className="truncate text-xs text-subtle">{docTypeLabel(d.doc_type)} · {d.source_name} · {d.human_verified ? 'checked by a person' : 'matched automatically'}</p>
              </div>
              {d.is_published ? <Badge tone="ok">On website</Badge> : <Badge>Internal</Badge>}
              <a href={documentFileUrl(d.id)} target="_blank" rel="noreferrer" className="text-muted hover:text-primary" aria-label={`Open ${d.file_name}`}>
                <FileText className="size-4" />
              </a>
            </li>
          ))}
        </ul>
      )}
      <Suggested propertyId={propertyId} />
      <AttachDocument propertyId={propertyId} attached={attached} />
      <p className="text-xs text-subtle">Only brochures, flyers, plans and photos go on the website. Leases and reports stay internal.</p>
    </div>
  )
}

function Header({ property, onClose }: { property?: Property; onClose: () => void }) {
  return (
    <header className="flex items-start gap-3 px-6 py-5">
      <div className="min-w-0 flex-1">
        <h2 className="truncate text-lg font-medium text-ink">{property ? `${property.street_number} ${property.street_name}` : 'Add a property'}</h2>
        <p className="mt-0.5 text-sm text-muted">
          {property ? <>{property.city}, WA {property.zipcode} · <span className="font-mono text-xs">{property.property_code}</span></>
            : 'It can take documents straight away and appears on the website if you leave it shown.'}
        </p>
        {property && (
          <div className="mt-2 flex items-center gap-3">
            {property.is_listed === false ? <Badge tone="warn">Hidden from website</Badge> : <Badge tone="ok">On website</Badge>}
            {property.is_listed !== false && (
              <a href={`${WEBSITE_URL}/properties/${property.id}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
                View listing <ExternalLink className="size-3" aria-hidden />
              </a>
            )}
          </div>
        )}
      </div>
      <IconButton label="Close (Esc)" onClick={onClose}><X className="size-4" /></IconButton>
    </header>
  )
}

/** Side panel for one property (or a new one when ``id`` is null): documents first, details below. Esc closes. */
export function PropertyDrawer({ id, onClose, onCreated }: { id: number | null; onClose: () => void; onCreated: (id: number) => void }) {
  const property = useProperty(id)
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const loading = id !== null && !property.data
  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-modal="true" aria-label="Property">
      <button type="button" className="absolute inset-0 animate-fade-in bg-night/40" onClick={onClose} aria-label="Close" />
      <div className="relative flex h-full w-full max-w-[560px] animate-slide-in flex-col overflow-y-auto bg-surface shadow-pop">
        {property.isError ? <div className="m-auto w-96"><ErrorState error={property.error} /></div>
          : loading ? <Spinner className="m-auto" />
            : (
              <>
                <Header property={property.data} onClose={onClose} />
                {id !== null && <Section title="Documents" hint="What is filed to this building and whether visitors can see it."><Documents propertyId={id} /></Section>}
                <Section title="Details" hint={id === null ? undefined : 'Changes show on the website as soon as you save.'}>
                  <PropertyForm key={id ?? 'new'} property={property.data} onSaved={(saved) => { if (id === null) onCreated(saved.id) }} />
                </Section>
              </>
            )}
      </div>
    </div>
  )
}
