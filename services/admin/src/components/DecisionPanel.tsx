import { Check, ChevronDown, CircleCheck, Globe, Lock, Plus, Trash2, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import type { Candidate, DocumentDetail } from '@propdocs/shared/api/types'
import { cx, formatDateTime, titleCase } from '@propdocs/shared/lib/format'
import { Badge, StatusBadge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { DocTypeIcon, docTypeLabel } from '@propdocs/shared/ui/DocType'
import { Kbd } from '@propdocs/shared/ui/Feedback'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useAssign, useCoverProperty, useDiscard } from '../api/hooks'
import { BandBadge, EvidenceList, evidenceLines, matchBand, WhyDetails } from './Evidence'
import { Journey } from './Journey'
import { PropertyHoverCard, PropertyThumb } from './PropertyHoverCard'
import { PropertyPicker } from './PropertyPicker'

const DISCARD_REASONS = ['Not a property document', 'Duplicate of another file', 'Wrong or outdated version', 'Unreadable']
const DECIDED = new Set(['APPROVED', 'DISCARDED', 'SUPERSEDED', 'SOURCE_REMOVED', 'ERROR'])

function CandidateCard({
  candidate, others, assigned, confirm, busy, onAssign,
}: { candidate: Candidate; others: Candidate[]; assigned: boolean; confirm: boolean; busy: boolean; onAssign: () => void }) {
  return (
    <li className={cx('rounded-lg p-3 ring-1', assigned ? 'bg-ok-soft/60 ring-ok/30' : 'bg-surface ring-line')}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <PropertyThumb id={candidate.property_id} className="size-10" />
          <div className="min-w-0">
            <p className="flex items-center gap-2 text-sm font-medium text-ink">
              <span className="text-xs text-subtle">#{candidate.rank}</span>
              <PropertyHoverCard id={candidate.property_id}>
                <Link to={`/properties?property=${candidate.property_id}`} className="truncate underline-offset-2 hover:underline">{candidate.address ?? 'Unknown property'}</Link>
              </PropertyHoverCard>
            </p>
            <p className="mt-0.5 font-mono text-[11px] text-muted">{candidate.property_code}</p>
          </div>
        </div>
        <BandBadge band={matchBand(candidate, others)} />
      </div>
      <EvidenceList lines={evidenceLines(candidate, others)} />
      <WhyDetails candidate={candidate} />
      <div className="mt-3 flex items-center justify-between">
        {assigned && confirm ? (
          <Button size="xs" variant="success" icon={<Check className="size-3.5" />} disabled={busy} onClick={onAssign}>
            Yes, this is right
          </Button>
        ) : assigned ? (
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
  const [mode, setMode] = useState<'none' | 'correct' | 'cover' | 'discard'>('none')
  const [showText, setShowText] = useState(false)
  const cover = useCoverProperty()
  const busy = assign.isPending || discard.isPending || cover.isPending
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
  const doCover = (propertyId: number, remove = false) =>
    cover.mutate({ id: doc.id, propertyId, remove }, {
      onSuccess: () => {
        setMode('none')
        toast.push('ok', remove ? 'Taken off that property' : 'Filed under this property too')
      },
      onError: (error) => toast.push('bad', 'Change rejected', error.message),
    })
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
          {detail.is_spot_check && <Badge tone="info">Spot check: is this right?</Badge>}
          {detail.assignment && (
            <Badge tone={detail.assignment.is_published ? 'ok' : 'neutral'}>
              {detail.assignment.is_published ? <Globe className="size-3" /> : <Lock className="size-3" />}
              {detail.assignment.is_published ? 'Published' : 'Internal only'}
            </Badge>
          )}
          {detail.assignment && (
            <span className="text-xs text-muted">
              {detail.assignment.method === 'HUMAN' ? 'confirmed by a reviewer' : 'matched automatically'}
            </span>
          )}
        </div>
      </div>

      <section className="space-y-3 p-5">
        <h4 className="eyebrow text-muted">Which property is this?</h4>
        {detail.candidates.length === 0 ? (
          <p className="rounded-lg bg-canvas p-3 text-sm text-muted">The engine found no candidate. Assign manually or discard.</p>
        ) : (
          <ul className="space-y-2">
            {detail.candidates.map((c) => (
              <CandidateCard
                key={c.rank}
                candidate={c}
                others={detail.candidates}
                busy={busy}
                confirm={detail.is_spot_check}
                assigned={detail.filed_under.some((f) => f.property_id === c.property_id) && doc.status !== 'DISCARDED'}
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
            {detail.filed_under.length > 0 && doc.status !== 'DISCARDED' && (
              <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setMode(mode === 'cover' ? 'none' : 'cover')}>
                Covers another property too
              </Button>
            )}
            <Button size="sm" variant="danger" icon={<Trash2 className="size-3.5" />} onClick={() => setMode(mode === 'discard' ? 'none' : 'discard')}>
              Discard
            </Button>
          </div>
        )}
        {detail.filed_under.length > 1 && (
          <div className="rounded-lg bg-canvas p-3 shadow-card">
            <p className="text-xs font-medium text-ink-2">Filed under {detail.filed_under.length} properties</p>
            <ul className="mt-2 space-y-1.5">
              {detail.filed_under.map((f) => (
                <li key={f.property_id} className="flex items-center justify-between gap-3 text-sm text-ink">
                  <span className="min-w-0 truncate">{f.address} <span className="font-mono text-[11px] text-muted">{f.property_code}</span></span>
                  <Button size="xs" variant="secondary" disabled={busy} onClick={() => doCover(f.property_id, true)}>Remove</Button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {mode === 'cover' && <PropertyPicker busy={busy} onPick={(pid) => doCover(pid)} />}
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
        {detail.ocr_confidence != null && (
          <p className={cx('mt-2 text-xs', detail.ocr_confidence < 80 ? 'text-warn' : 'text-muted')}>
            Read from a scan. The reader was {Math.round(detail.ocr_confidence)}% sure of the words.
          </p>
        )}
        {showText && (
          <pre className="mt-3 max-h-64 overflow-y-auto rounded-lg bg-canvas p-3 font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-ink-2">
            {detail.text_excerpt || '(no text layer)'}
          </pre>
        )}
      </section>

      <section className="border-t border-line p-5">
        <h4 className="eyebrow text-muted">Journey</h4>
        <Journey detail={detail} />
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
