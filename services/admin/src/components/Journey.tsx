import { Database, FileSearch, FolderInput, Globe, Scale } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

import type { DocumentDetail } from '@propdocs/shared/api/types'
import { cx } from '@propdocs/shared/lib/format'
import { docTypeLabel } from '@propdocs/shared/ui/DocType'

interface Step {
  icon: LucideIcon
  title: string
  detail: string
  done: boolean
}

const WAITING = new Set(['NEEDS_REVIEW', 'CONFLICT', 'EXTRACTED', 'NEW'])

/** The document's lineage in five steps, from the repository it was found in to the public site. */
function steps(detail: DocumentDetail): Step[] {
  const doc = detail.document
  const lineage = detail.lineage
  const matcher = lineage?.model_version
    ? lineage.model_version.startsWith('fs-') ? `the learned matcher (${lineage.model_version})` : `the rule matcher (${lineage.model_version})`
    : null
  const published = detail.assignment?.is_published
  return [
    { icon: FolderInput, title: `Found in ${lineage?.source ?? doc.source_name}`, detail: detail.rel_path, done: true },
    {
      icon: Database,
      title: lineage?.stored_in ? 'Stored once in object storage' : 'Read from the source',
      detail: lineage?.stored_in && lineage.object_key ? lineage.object_key : `sha256 ${lineage?.sha256.slice(0, 16) ?? ''}…`,
      done: Boolean(lineage?.stored_in),
    },
    {
      icon: FileSearch,
      title: doc.status === 'ERROR' ? 'Could not be read' : `Read as ${docTypeLabel(doc.doc_type).toLowerCase()}`,
      detail: doc.status === 'ERROR' ? (doc.error_code ?? 'unreadable') : `${detail.page_count} page${detail.page_count === 1 ? '' : 's'}`,
      done: doc.status !== 'ERROR',
    },
    {
      icon: Scale,
      title: matcher ? `Matched by ${matcher}` : detail.candidates.length ? 'Matched (before versions were recorded)' : 'Not matched yet',
      detail: lineage?.policy_version ? `thresholds ${lineage.policy_version}` : '',
      done: Boolean(matcher) || detail.candidates.length > 0,
    },
    {
      icon: Globe,
      title: published ? 'Live on the public site' : WAITING.has(doc.status) ? 'Waiting for a person' : 'Not public',
      detail: detail.assignment?.method === 'HUMAN' ? 'confirmed by a reviewer' : detail.assignment ? 'matched automatically' : '',
      done: Boolean(published),
    },
  ]
}

export function Journey({ detail }: { detail: DocumentDetail }) {
  return (
    <ol className="mt-3 space-y-2.5">
      {steps(detail).map((step) => (
        <li key={step.title} className="flex gap-2.5">
          <span className={cx('mt-0.5 grid size-6 shrink-0 place-items-center rounded-full', step.done ? 'bg-primary-soft text-primary' : 'bg-canvas text-subtle shadow-card')}>
            <step.icon className="size-3.5" aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="text-[12.5px] font-medium text-ink">{step.title}</p>
            {step.detail && <p className="truncate font-mono text-[10.5px] text-muted" title={step.detail}>{step.detail}</p>}
          </div>
        </li>
      ))}
    </ol>
  )
}
