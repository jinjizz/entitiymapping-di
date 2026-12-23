import { ArrowRightLeft, Check, ChevronDown, CircleCheck, Globe, Lock, Plus, Trash2 } from 'lucide-react'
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

const HISTORY: Record<string, string> = {
  AUTO_ACCEPT: 'Filed automatically', ROUTE_REVIEW: 'Sent to a person', ROUTE_REJECT: 'No property found', FLAG_CONFLICT: 'Conflict found',
  EXTRACT_ERROR: 'Could not be read', HUMAN_APPROVE: 'Approved', HUMAN_CORRECT: 'Moved to another property', HUMAN_DISCARD: 'Discarded',
  HUMAN_ADD: 'Filed under one more property', HUMAN_REMOVE: 'Taken off a property', SUPERSEDE: 'Replaced by a newer one',
  SOURCE_REMOVED: 'Removed at the source', SOURCE_CHANGED: 'New version at the source',
}
const DISCARD_REASONS = ['Not a property document', 'Duplicate of another file', 'Wrong or outdated version', 'Unreadable']
const DECIDED = new Set(['APPROVED', 'DISCARDED', 'SUPERSEDED', 'SOURCE_REMOVED', 'ERROR'])
const STREET = (address: string | null) => (address ?? 'Unknown property').split(',')

function CandidateCard({
  candidate, others, assigned, confirm, shortcut, busy, onAssign,
}: { candidate: Candidate; others: Candidate[]; assigned: boolean; confirm: boolean; shortcut: boolean; busy: boolean; onAssign: () => void }) {
  // A weak suggestion never gets the big green button: agreeing with it must take a second thought.
  const likely = candidate.rank === 1 && candidate.score >= 0.5
  return (
    <li className={cx('rounded-xl p-3.5 ring-1', assigned ? 'bg-ok-soft/60 ring-ok/30' : 'bg-surface ring-line')}>
      <div className="mb-3 flex items-center justify-between gap-3">
        <BandBadge band={matchBand(candidate, others)} />
        <WhyDetails candidate={candidate} />
      </div>
      <div className="flex items-center gap-3">
        <PropertyThumb id={candidate.property_id} className="size-11" />
        <div className="min-w-0 flex-1">
          <PropertyHoverCard id={candidate.property_id}>
            <Link to={`/properties?property=${candidate.property_id}`} className="text-[15px] leading-5 font-medium text-ink underline-offset-2 hover:underline">{STREET(candidate.address)[0]}</Link>
          </PropertyHoverCard>
          <p className="truncate text-xs text-muted">{STREET(candidate.address).slice(1).join(',').trim()} · <span className="font-mono">{candidate.property_code}</span></p>
        </div>
      </div>
      <EvidenceList lines={evidenceLines(candidate, others)} />
      <div className="mt-3.5 flex items-center gap-3">
        {assigned && !confirm ? (
          <span className="flex items-center gap-1.5 text-sm font-medium text-ok">
            <CircleCheck className="size-4" aria-hidden /> Filed here
          </span>
        ) : (
          <Button variant={assigned || likely ? 'success' : 'secondary'} icon={<Check className="size-4" />} disabled={busy} onClick={onAssign}>
            {assigned ? 'Yes, this is right' : likely ? 'Yes, file it here' : 'File it here anyway'}
          </Button>
        )}
        {shortcut && candidate.rank === 1 && !assigned && <span className="hidden items-center gap-1 text-xs text-muted lg:flex">or press <Kbd>A</Kbd></span>}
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
  const [showRest, setShowRest] = useState(false)
  const cover = useCoverProperty()
  const busy = assign.isPending || discard.isPending || cover.isPending
  const decided = DECIDED.has(doc.status)
  const isFiled = (propertyId: number) => detail.filed_under.some((f) => f.property_id === propertyId) && doc.status !== 'DISCARDED'
  // The likely ones first. The rest stay folded away unless it is a close call, when both need to be seen.
  const likely = detail.candidates.filter((c) => c.rank === 1 || isFiled(c.property_id) || c.score >= 0.5)
  const rest = detail.candidates.filter((c) => !likely.includes(c))

  const doAssign = (propertyId: number, label: string) =>
    assign.mutate(
      { id: doc.id, propertyId },
      {
        onSuccess: (result) => {
          setMode('none')
          toast.push('ok', label, result.assignment?.is_published ? 'It is on the website now.' : 'This type of document stays internal.')
          onDecided?.()
        },
        onError: (error) => toast.push('bad', 'Not saved', error.message),
      },
    )
  const doCover = (propertyId: number, remove = false) =>
    cover.mutate({ id: doc.id, propertyId, remove }, {
      onSuccess: () => {
        setMode('none')
        toast.push('ok', remove ? 'Taken off that property' : 'Filed under this property too')
      },
      onError: (error) => toast.push('bad', 'Not saved', error.message),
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
        onError: (error) => toast.push('bad', 'Not saved', error.message),
      },
    )

  return (
    <div className="flex h-full flex-col overflow-y-auto">
      <div className="border-b border-line p-5">
        <div className="flex items-center gap-2 text-xs text-muted">
          <DocTypeIcon docType={doc.doc_type} className="size-3.5" />
          {docTypeLabel(doc.doc_type)} · {detail.page_count} page{detail.page_count === 1 ? '' : 's'}
        </div>
        <h3 className="mt-1.5 text-base font-medium break-words text-ink">{doc.file_name}</h3>
        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          <StatusBadge status={doc.status} />
          {detail.is_spot_check && <Badge tone="info">Is this right?</Badge>}
          {detail.assignment && (
            <Badge tone={detail.assignment.is_published ? 'ok' : 'neutral'}>
              {detail.assignment.is_published ? <Globe className="size-3" /> : <Lock className="size-3" />}
              {detail.assignment.is_published ? 'On the website' : 'Not public'}
            </Badge>
          )}
        </div>
      </div>

      <section className="space-y-3 p-5">
        <h4 className="text-sm font-medium text-ink">{decided || (isFiled(detail.candidates[0]?.property_id) && !detail.is_spot_check) ? 'Where it is filed' : (detail.candidates[0]?.score ?? 0) < 0.5 && detail.candidates.length > 0 ? 'No good match. The closest is:' : 'Which property is this about?'}</h4>
        {detail.candidates.length === 0 ? (
          <p className="rounded-lg bg-canvas p-3 text-sm text-muted">PropDocs found no property for this one. Choose it yourself, or discard the document.</p>
        ) : (
          <ul className="space-y-2.5">
            {(showRest ? detail.candidates : likely).map((c) => (
              <CandidateCard
                key={c.rank}
                candidate={c}
                others={detail.candidates}
                busy={busy}
                confirm={detail.is_spot_check}
                shortcut={Boolean(onDecided)}
                assigned={isFiled(c.property_id)}
                onAssign={() => doAssign(c.property_id, `Filed under ${STREET(c.address)[0]}`)}
              />
            ))}
          </ul>
        )}

        {rest.length > 0 && (
          <button type="button" onClick={() => setShowRest((v) => !v)} className="cursor-pointer text-sm font-medium text-primary hover:underline">
            {showRest ? 'Hide the unlikely ones' : `Show ${rest.length} unlikely ${rest.length === 1 ? 'match' : 'matches'}`}
          </button>
        )}

        {doc.status !== 'ERROR' && (
          <div className="flex flex-wrap gap-2 border-t border-line pt-4">
            <Button size="sm" icon={<ArrowRightLeft className="size-3.5" />} onClick={() => setMode(mode === 'correct' ? 'none' : 'correct')}>
              Another property
            </Button>
            {detail.filed_under.length > 0 && doc.status !== 'DISCARDED' && (
              <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setMode(mode === 'cover' ? 'none' : 'cover')}>
                Also covers…
              </Button>
            )}
            <Button size="sm" variant="ghost" className="text-bad hover:text-bad" icon={<Trash2 className="size-3.5" />} onClick={() => setMode(mode === 'discard' ? 'none' : 'discard')}>
              Discard
            </Button>
          </div>
        )}
        {detail.filed_under.length > 1 && (
          <div className="rounded-xl bg-canvas p-3 shadow-card">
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
        {mode === 'correct' && <PropertyPicker busy={busy} onPick={(pid) => doAssign(pid, 'Filed where you said')} />}
        {mode === 'discard' && (
          <div className="grid grid-cols-1 gap-1.5 rounded-xl bg-canvas p-3 shadow-card">
            <p className="text-xs font-medium text-ink-2">Why discard it?</p>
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
          <p className="text-xs text-muted">You can still change this. Every change is recorded.</p>
        )}
      </section>

      <section className="border-t border-line p-5">
        <button type="button" onClick={() => setShowText((v) => !v)} className="flex w-full items-center justify-between">
          <h4 className="text-sm font-medium text-ink">Text PropDocs read</h4>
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
        <details className="group">
          <summary className="flex cursor-pointer list-none items-center justify-between text-sm font-medium text-ink">
            Where it came from <ChevronDown className="size-4 text-subtle transition-transform group-open:rotate-180" aria-hidden />
          </summary>
          <Journey detail={detail} />
        </details>
      </section>

      <section className="border-t border-line p-5">
        <h4 className="text-sm font-medium text-ink">History</h4>
        <ol className="mt-3 space-y-3 border-l border-line pl-4">
          {detail.audit.map((entry) => (
            <li key={entry.id} className="relative text-xs">
              <span className={cx('absolute top-1 -left-[21px] size-2.5 rounded-full ring-2 ring-surface', entry.method === 'HUMAN' ? 'bg-primary' : 'bg-subtle')} />
              <p className="text-[13px] font-medium text-ink">{HISTORY[entry.action] ?? titleCase(entry.action)}</p>
              <p className="text-muted">
                {entry.actor.startsWith('resolver-engine') ? 'PropDocs' : entry.actor} · {formatDateTime(entry.created_at)}
              </p>
              {entry.note && entry.method === 'HUMAN' && <p className="mt-0.5 text-ink-2">{entry.note}</p>}
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
