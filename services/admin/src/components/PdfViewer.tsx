import { ExternalLink, FileWarning } from 'lucide-react'

import type { DocumentDetail } from '@propdocs/shared/api/types'
import { EmptyState } from '@propdocs/shared/ui/Feedback'

import { adminFileUrl } from '../api/hooks'
import { SourceLogo } from './SourceLogo'

const ERROR_HELP: Record<string, string> = {
  NO_TEXT_LAYER: 'A scan too poor to read. Matching used the file name and folder only, so a person decides.',
  FILE_MISSING: 'The file is no longer in its source location.',
}

export function PdfViewer({ detail }: { detail: DocumentDetail }) {
  const doc = detail.document
  const unreadable = doc.status === 'ERROR'
  const url = adminFileUrl(doc.id)
  return (
    <div className="flex h-full flex-col bg-sidebar">
      <div className="flex h-10 items-center justify-between gap-3 border-b border-line bg-surface px-4 text-[13px] text-muted">
        <span className="truncate" title={`${doc.source_name} / ${detail.rel_path}`}>
          <SourceLogo name={doc.source_name} className="mr-1.5 inline size-4 align-[-3px]" />{doc.source_name} / {detail.rel_path}
        </span>
        <a href={url} target="_blank" rel="noreferrer" className="flex shrink-0 items-center gap-1 font-medium hover:text-ink">
          Open <ExternalLink className="size-3.5" aria-hidden />
        </a>
      </div>
      {unreadable ? (
        <div className="flex flex-1 items-center justify-center">
          <EmptyState
            icon={<FileWarning className="size-5" />}
            title="This file could not be read"
            description={ERROR_HELP[doc.error_code ?? ''] ?? 'It is damaged, or not really a PDF. Replace it at the source and PropDocs will read it on the next run.'}
          />
        </div>
      ) : (
        <>
          {doc.error_code && (
            <p className="bg-warn-soft px-4 py-2 text-[13px] text-ink-2">
              {ERROR_HELP[doc.error_code] ?? 'Only part of this file could be read.'}
            </p>
          )}
          <iframe key={doc.id} src={`${url}#toolbar=0&view=FitH`} title={doc.file_name} className="w-full flex-1 bg-white" />
        </>
      )}
    </div>
  )
}
