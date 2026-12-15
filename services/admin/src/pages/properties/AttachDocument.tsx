import { Paperclip } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@propdocs/shared/ui/Button'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'
import { SearchInput } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAssign, useDocuments } from '../../api/hooks'
import { SourceLogo } from '../../components/SourceLogo'

/** Find a document by file name and file it to this property. Filing it is a person's approval, like the review
 * queue; whether it then shows on the website still depends on its type. */
export function AttachDocument({ propertyId, attached }: { propertyId: number; attached: Set<number> }) {
  const [q, setQ] = useState('')
  const toast = useToast()
  const assign = useAssign()
  const results = useDocuments({ status: [], doc_type: [], q, page: 1, page_size: 6 })
  const rows = q.trim().length < 2 ? [] : (results.data?.items ?? []).filter((d) => d.status !== 'ERROR' && !attached.has(d.id))

  const attach = (id: number, name: string) =>
    assign.mutate({ id, propertyId }, {
      onSuccess: () => toast.push('ok', 'Document attached', name),
      onError: (error) => toast.push('bad', 'Could not attach', error instanceof Error ? error.message : undefined),
    })

  return (
    <div>
      <SearchInput value={q} onChange={setQ} placeholder="Search documents by file name" aria-label="Search documents to attach" />
      {rows.length > 0 && (
        <ul className="mt-2 divide-y divide-line rounded-xl bg-surface shadow-card">
          {rows.map((d) => (
            <li key={d.id} className="flex items-center gap-3 px-3 py-2">
              <DocTypeIcon docType={d.doc_type} className="size-4 shrink-0 text-muted" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm text-ink">{d.file_name}</p>
                <p className="truncate text-xs text-subtle">{docTypeLabel(d.doc_type)} · <SourceLogo name={d.source_name} className="mr-1 inline size-3.5 align-[-3px]" />{d.source_name}{d.top_property_code ? ` · suggested ${d.top_property_code}` : ''}</p>
              </div>
              <Button size="xs" icon={<Paperclip className="size-3.5" />} loading={assign.isPending && assign.variables?.id === d.id} onClick={() => attach(d.id, d.file_name)}>
                Attach
              </Button>
            </li>
          ))}
        </ul>
      )}
      {q.trim().length >= 2 && results.data && rows.length === 0 && (
        <p className="mt-2 text-xs text-subtle">No documents match “{q}”.</p>
      )}
    </div>
  )
}
