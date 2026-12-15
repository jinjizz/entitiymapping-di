import { ExternalLink, FileWarning } from 'lucide-react'

import type { DocumentDetail } from '@propdocs/shared/api/types'
import { EmptyState } from '@propdocs/shared/ui/Feedback'

import { adminFileUrl } from '../api/hooks'
import { SourceLogo } from './SourceLogo'

const ERROR_HELP: Record<string, string> = {
  NO_TEXT_LAYER: 'Scanned image with no text layer. Matching used the file name and folder only; OCR is the planned fix.',
  FILE_MISSING: 'The file is no longer in its source location.',
}

export function PdfViewer({ detail }: { detail: DocumentDetail }) {
  const doc = detail.document
  const unreadable = doc.status === 'ERROR'
  const url = adminFileUrl(doc.id)
  return (
    <div className="flex h-full flex-col bg-night-2">
      <div className="flex h-10 items-center justify-between gap-3 border-b border-white/10 px-4 text-xs text-white/70">
        <span className="truncate font-mono" title={`${doc.source_name} / ${detail.rel_path}`}>
          <SourceLogo name={doc.source_name} className="mr-1 inline size-3.5 align-[-3px]" />{doc.source_name} / {detail.rel_path}
        </span>
        <a href={url} target="_blank" rel="noreferrer" className="flex shrink-0 items-center gap-1 hover:text-white">
          Open <ExternalLink className="size-3.5" aria-hidden />
        </a>
      </div>
      {unreadable ? (
        <div className="flex flex-1 items-center justify-center">
          <EmptyState
            className="text-white"
            icon={<FileWarning className="size-5" />}
            title="This file could not be read"
            description={`${doc.error_code ?? 'Unknown error'}. ${ERROR_HELP[doc.error_code ?? ''] ?? 'The file is damaged or is not really a PDF. It cannot be mapped until it is replaced at the source.'}`}
          />
        </div>
      ) : (
        <>
          {doc.error_code && (
            <p className="bg-warn px-4 py-1.5 text-xs font-medium text-white">
              {doc.error_code}: {ERROR_HELP[doc.error_code] ?? 'Partial extraction.'}
            </p>
          )}
          <iframe key={doc.id} src={`${url}#view=FitH`} title={doc.file_name} className="w-full flex-1 bg-white" />
        </>
      )}
    </div>
  )
}
