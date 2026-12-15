import { ChevronDown, ExternalLink } from 'lucide-react'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'

import { useAccess } from '../../api/access'
import type { AttachedDocument } from '../../api/properties'
import { documentFileUrl } from '../../api/properties'
import { SourceLogo } from '../../components/SourceLogo'

/** One document in a property's panel. Click it to read it right here in a small viewer; the Documents team also
 * gets a link to the full review panel, which shows the other buildings it might belong to. */
export function DocumentRow({ doc, detail, aside }: { doc: AttachedDocument; detail?: string; aside?: ReactNode }) {
  const [open, setOpen] = useState(false)
  const { can } = useAccess()
  return (
    <li className="bg-surface">
      <div className="flex items-center gap-3 px-3 py-2.5">
        <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open} className="flex min-w-0 flex-1 items-center gap-3 text-left">
          <DocTypeIcon docType={doc.doc_type} className="size-4 shrink-0 text-muted" />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm text-ink">{doc.file_name}</span>
            <span className="block truncate text-xs text-subtle">{docTypeLabel(doc.doc_type)} · <SourceLogo name={doc.source_name} className="mr-1 inline size-3.5 align-[-3px]" />{doc.source_name}{detail ? ` · ${detail}` : ''}</span>
          </span>
          <ChevronDown className={cx('size-4 shrink-0 text-subtle transition-transform', open && 'rotate-180')} aria-hidden />
        </button>
        {aside}
      </div>
      {open && (
        <div className="px-3 pb-3">
          <iframe title={`Preview of ${doc.file_name}`} src={`${documentFileUrl(doc.id)}#toolbar=0&view=FitH`} className="h-80 w-full rounded-lg bg-canvas ring-1 ring-line" />
          <div className="mt-2 flex items-center gap-4 text-xs">
            <a href={documentFileUrl(doc.id)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-primary hover:underline">
              Open full size <ExternalLink className="size-3" aria-hidden />
            </a>
            {can('matching') && (
              <Link to={`/documents?doc=${doc.id}`} className="font-medium text-primary hover:underline">Other buildings it may belong to</Link>
            )}
          </div>
        </div>
      )}
    </li>
  )
}
