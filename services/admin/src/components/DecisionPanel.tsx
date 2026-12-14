import { Check, ChevronDown, CircleCheck, Globe, Lock, Trash2, Undo2 } from 'lucide-react'
import { useState } from 'react'

import type { Candidate, DocumentDetail } from '@propdocs/shared/api/types'
import { cx, formatDateTime, formatScore, titleCase } from '@propdocs/shared/lib/format'
import { Badge, ScoreBar, StatusBadge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'
import { Kbd } from '@propdocs/shared/ui/Feedback'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAssign, useDiscard } from '../api/hooks'
import { PropertyPicker } from './PropertyPicker'

const DISCARD_REASONS = ['Not a property document', 'Duplicate of another file', 'Wrong or outdated version', 'Unreadable']
const DECIDED = new Set(['APPROVED', 'DISCARDED', 'SUPERSEDED', 'SOURCE_REMOVED', 'ERROR'])

/** Splits a reason like "CODE_EXACT(FILENAME) + ADDR 1.00 + ZIP_MATCH" into readable evidence chips. */
function Evidence({ reason }: { reason: string }) {
  return (
    <div className="mt-2 flex flex-wrap gap-1">
      {reason.split(' + ').map((part) => (
        <span key={part} className="rounded bg-ink/5 px-1.5 py-0.5 font-mono text-[10.5px] text-ink-2">
          {part}
        </span>
      ))}
    </div>
  )
}

function CandidateCard({
  candidate, assigned, busy, onAssign,
}: { candidate: Candidate; assigned: boolean; busy: boolean; onAssign: () => void }) {
  return (
    <li className={cx('rounded-lg p-3 ring-1', assigned ? 'bg-ok-soft/60 ring-ok/30' : 'bg-surface ring-line')}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex items-center gap-2 text-sm font-medium text-ink">
            <span className="text-xs text-subtle">#{candidate.rank}</span>
            <span className="truncate">{candidate.address ?? 'Unknown property'}</span>
          </p>
          <p className="mt-0.5 font-mono text-[11px] text-muted">{candidate.property_code}</p>
        </div>
        <ScoreBar score={candidate.score} />
      </div>
      <Evidence reason={candidate.reason} />
      <div className="mt-3 flex items-center justify-between">
        {assigned ? (
          <span className="flex items-center gap-1 text-xs font-medium text-ok">
            <CircleCheck className="size-3.5" aria-hidden /> Current mapping
          </span>
        ) : (
          <Button size="xs" variant={candidate.rank === 1 ? 'success' : 'secondary'} icon={<Check className="size-3.5" />} disabled={busy} onClick={onAssign}>
            {candidate.rank === 1 ? 'Approve' : 'Assign here'}
          </Button>
        )}
        {candidate.rank === 1 && !assigned && (
          <span className="flex items-center gap-1 text-[11px] text-subtle">
            <Kbd>A</Kbd> approve
          </span>
        )}
      </div>
    </li>
  )
}

export function DecisionPanel({ detail, onDecided }: { detail: DocumentDetail; onDecided?: () => void }) {
  const doc = detail.document
  const assign = useAssign()
  const discard = useDiscard()
  const toast = useToast()
  const [mode, setMode] = useState<'none' | 'correct' | 'discard'>('none')
  const [showText, setShowText] = useState(false)
  const busy = assign.isPending || discard.isPending
  const decided = DECIDED.has(doc.status)

  const doAssign = (propertyId: number, label: string) =>
    assign.mutate(
      { id: doc.id, propertyId },
      {
        onSuccess: (result) => {
          setMode('none')
          toast.push('ok', label, result.assignment?.is_published ? 'Now live on the public listing.' : 'Mapped internally (type is not public).')
          onDecided?.()
        },
        onError: (error) => toast.push('bad', 'Decision rejected', error.message),
      },
    )
  const doDiscard = (reason: string) =>
    discard.mutate(
      { id: doc.id, reason },
      {
        onSuccess: () => {
          setMode('none')
          toast.push('info', 'Document discarded', reason)
          onDecided?.()
        },
        onError: (error) => toast.push('bad', 'Discard rejected', error.message),
      },
    )

  return (
    <div className="flex h-full flex-col overflow-y-auto">
      <div className="border-b border-line p-5">
        <div className="flex items-center gap-2 text-xs text-muted">
          <DocTypeIcon docType={doc.doc_type} className="size-3.5" />
          {docTypeLabel(doc.doc_type)} · {detail.page_count} page{detail.page_count === 1 ? '' : 's'} · #{doc.id}
        </div>
        <h3 className="mt-1.5 text-base font-medium break-words text-ink">{doc.file_name}</h3>
        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          <StatusBadge status={doc.status} />
          {detail.assignment && (
            <Badge tone={detail.assignment.is_published ? 'ok' : 'neutral'}>
              {detail.assignment.is_published ? <Globe className="size-3" /> : <Lock className="size-3" />}
              {detail.assignment.is_published ? 'Published' : 'Internal only'}
            </Badge>
          )}
          {detail.assignment && (
            <span className="text-xs text-muted">
              by {detail.assignment.method === 'HUMAN' ? 'reviewer' : 'engine'} · {formatScore(detail.assignment.score)}
            </span>
          )}
        </div>
      </div>

      <section className="space-y-3 p-5">
        <h4 className="eyebrow text-muted">Candidate properties</h4>
        {detail.candidates.length === 0 ? (
          <p className="rounded-lg bg-canvas p-3 text-sm text-muted">The engine found no candidate. Assign manually or discard.</p>
        ) : (
          <ul className="space-y-2">
            {detail.candidates.map((c) => (
              <CandidateCard
                key={c.rank}
                candidate={c}
                busy={busy}
                assigned={detail.assignment?.property_id === c.property_id && doc.status !== 'DISCARDED'}
                onAssign={() => doAssign(c.property_id, c.rank === 1 ? 'Match approved' : 'Mapping corrected')}
              />
            ))}
          </ul>
        )}

        {doc.status !== 'ERROR' && (
          <div className="flex flex-wrap gap-2 pt-1">
            <Button size="sm" icon={<Undo2 className="size-3.5" />} onClick={() => setMode(mode === 'correct' ? 'none' : 'correct')}>
              Assign another property
            </Button>
            <Button size="sm" variant="danger" icon={<Trash2 className="size-3.5" />} onClick={() => setMode(mode === 'discard' ? 'none' : 'discard')}>
              Discard
            </Button>
          </div>
        )}
        {mode === 'correct' && <PropertyPicker busy={busy} onPick={(pid) => doAssign(pid, 'Mapping corrected')} />}
        {mode === 'discard' && (
          <div className="grid grid-cols-1 gap-1.5 rounded-lg bg-canvas p-3 shadow-card">
            <p className="text-xs font-medium text-ink-2">Why is this document being discarded?</p>
            {DISCARD_REASONS.map((reason) => (
              <button
                key={reason}
                type="button"
                disabled={busy}
                onClick={() => doDiscard(reason)}
                className="rounded-md bg-surface px-3 py-2 text-left text-sm text-ink shadow-card hover:ring-bad/40"
              >
                {reason}
              </button>
            ))}
          </div>
        )}
        {decided && doc.status !== 'ERROR' && (
          <p className="text-xs text-muted">Decided documents can still be corrected; every change is audited.</p>
        )}
      </section>

      <section className="border-t border-line p-5">
        <button type="button" onClick={() => setShowText((v) => !v)} className="flex w-full items-center justify-between">
          <h4 className="eyebrow text-muted">Extracted text</h4>
          <ChevronDown className={cx('size-4 text-subtle transition-transform', showText && 'rotate-180')} aria-hidden />
        </button>
        {showText && (
          <pre className="mt-3 max-h-64 overflow-y-auto rounded-lg bg-canvas p-3 font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-ink-2">
            {detail.text_excerpt || '(no text layer)'}
          </pre>
        )}
      </section>

      <section className="border-t border-line p-5">
        <h4 className="eyebrow text-muted">History</h4>
        <ol className="mt-3 space-y-3 border-l border-line pl-4">
          {detail.audit.map((entry) => (
            <li key={entry.id} className="relative text-xs">
              <span className={cx('absolute top-1 -left-[21px] size-2.5 rounded-full ring-2 ring-surface', entry.method === 'HUMAN' ? 'bg-primary' : 'bg-subtle')} />
              <p className="font-medium text-ink">{titleCase(entry.action)}</p>
              <p className="text-muted">
                {entry.actor} · {formatDateTime(entry.created_at)}
              </p>
              {entry.note && <p className="mt-0.5 text-ink-2">{entry.note}</p>}
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
