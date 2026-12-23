import { ChevronDown, CircleAlert, CircleCheck, CircleHelp } from 'lucide-react'
import { useState } from 'react'

import type { Candidate } from '@propdocs/shared/api/types'
import { cx } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'

/**
 * The reviewer's view of a match: a band in words and the sentences that decide it. Reviewers are property
 * people, not data scientists, so the default shows evidence, never a score. The numbers stay one click away
 * behind "Why this match", for whoever tunes the matcher.
 */

type Tone = 'ok' | 'warn' | 'bad'
interface Band {
  label: string
  tone: Tone
}
interface Line {
  text: string
  tone: Tone
}

const STRONG_ADDRESS = 0.75
const WEAK_ADDRESS = 0.25
const CLOSE_CALL = 0.05 // the engine's ambiguity margin: closer than this, a person decides

const f = (c: Candidate) => c.features as {
  code?: string | null
  code_location?: string | null
  address?: number
  address_role?: 'SUBJECT' | 'UNLABELLED' | 'OTHER_PARTY' | null
  subject_elsewhere?: boolean
  subjects_named?: number
  also_mentions?: number
  address_role_from?: 'LABEL' | 'MODEL' | null
  zip?: string
  alias?: boolean
  duplicate?: boolean
  match_weight?: { signal: string; label: string; level: string; bits: number }[]
  total_bits?: number
}

/** Plain-language band. A conflicting signal outranks a high score: the folder says one thing, the text another. */
export function matchBand(candidate: Candidate, others: Candidate[]): Band {
  if (folderDisagrees(candidate, others)) return { label: 'Conflicts with its folder', tone: 'bad' }
  const rivals = others.filter((o) => o.property_id !== candidate.property_id && o.score >= 0.5)
  if (candidate.score >= 0.5 && rivals.some((o) => Math.abs(o.score - candidate.score) < CLOSE_CALL)) {
    return { label: 'Two properties fit', tone: 'warn' }
  }
  if (candidate.score >= 0.9) return { label: 'Strong match', tone: 'ok' }
  if (candidate.score >= 0.5) return { label: 'Needs a look', tone: 'warn' }
  return { label: 'Weak match', tone: 'bad' }
}

/** Filed under one property's folder, while another candidate's address is what the document actually says. */
function folderDisagrees(candidate: Candidate, others: Candidate[]): Candidate | undefined {
  const features = f(candidate)
  if (features.code_location !== 'FOLDER' || (features.address ?? 0) >= STRONG_ADDRESS) return undefined
  return others.find((o) => o.property_id !== candidate.property_id && (f(o).address ?? 0) >= STRONG_ADDRESS)
}

/** The sentences a reviewer can check against the PDF in a few seconds, strongest first. */
export function evidenceLines(candidate: Candidate, others: Candidate[]): Line[] {
  const features = f(candidate)
  const code = candidate.property_code ?? 'this property'
  const lines: Line[] = []
  const rival = folderDisagrees(candidate, others)
  if (rival) {
    lines.push({ text: `Saved in ${code}'s folder, but the address inside matches ${rival.address ?? rival.property_code}.`, tone: 'bad' })
  }
  const close = others.find((o) => o.property_id !== candidate.property_id && o.score >= 0.5 && Math.abs(o.score - candidate.score) < CLOSE_CALL)
  if (close && candidate.score >= 0.5) {
    lines.push({ text: `${close.address ?? close.property_code} fits about as well; check which one the document names.`, tone: 'warn' })
  }
  if (features.address_role === 'OTHER_PARTY') {
    lines.push({ text: "This property's address appears only as someone else's (landlord, tenant, mailing or comparable).", tone: 'bad' })
  } else if (features.address_role === 'UNLABELLED' && !features.code) {
    lines.push({ text: 'The address appears, but nothing says it is the property the document is about.', tone: 'warn' })
  }
  if (features.subject_elsewhere) lines.push({ text: 'The document names a different property as its subject.', tone: 'bad' })
  if (features.subjects_named) lines.push({ text: `The document covers ${features.subjects_named} of your properties; attach it to each one it belongs to.`, tone: 'warn' })
  if (features.also_mentions && !features.subjects_named && !features.subject_elsewhere) {
    lines.push({ text: 'Another of your properties is mentioned too, and nothing in the document says why.', tone: 'warn' })
  }
  if (features.address_role === 'SUBJECT' && features.address_role_from === 'MODEL') {
    lines.push({ text: 'The wording around the address reads like the property the document is about.', tone: 'ok' })
  }
  if (features.duplicate) lines.push({ text: 'An identical copy of this file was already approved for this property.', tone: 'ok' })
  if (features.alias) lines.push({ text: 'A reviewer matched a file like this to this property before.', tone: 'ok' })
  if (features.code === 'CODE_EXACT') {
    const where = { FILENAME: 'the file name', FOLDER: 'the folder name', TEXT: 'the document text' }[features.code_location ?? 'TEXT']
    lines.push({ text: `Property code ${code} appears in ${where}.`, tone: 'ok' })
  } else if (features.code === 'PARCEL_EXACT') {
    lines.push({ text: "The property's parcel number appears in the document.", tone: 'ok' })
  } else if (features.code === 'CODE_NEAR') {
    lines.push({ text: `A code one typo away from ${code} appears; check it is the same property.`, tone: 'warn' })
  }
  const address = features.address ?? 0
  if (address >= 0.95) lines.push({ text: 'The street address inside the document matches.', tone: 'ok' })
  else if (address >= STRONG_ADDRESS) lines.push({ text: 'The street address inside the document mostly matches.', tone: 'ok' })
  else if (address >= WEAK_ADDRESS) lines.push({ text: 'The street address only partly matches.', tone: 'warn' })
  else if (!features.code && !features.alias) lines.push({ text: 'No code and no matching address were found.', tone: 'bad' })
  if (features.zip === 'ZIP_MATCH') lines.push({ text: 'Same postcode.', tone: 'ok' })
  else if (features.zip === 'ZIP_MISMATCH') lines.push({ text: 'The postcode in the document is different.', tone: 'bad' })
  return lines
}

const ICON = { ok: CircleCheck, warn: CircleHelp, bad: CircleAlert }
const ICON_TONE = { ok: 'text-ok', warn: 'text-warn', bad: 'text-bad' }
/** A band from a score alone, for lists where per-signal evidence is not loaded. */
export function scoreBand(score: number | null, status?: string): Band | null {
  if (status === 'CONFLICT') return { label: 'Conflict', tone: 'bad' }
  if (score === null) return null
  if (status === 'NEEDS_REVIEW' && score >= 0.9) return { label: 'Close call', tone: 'warn' }
  if (score >= 0.9) return { label: 'Strong match', tone: 'ok' }
  if (score >= 0.5) return { label: 'Needs a look', tone: 'warn' }
  return { label: 'Weak match', tone: 'bad' }
}

export function ScoreBandBadge({ score, status }: { score: number | null; status?: string }) {
  const band = scoreBand(score, status)
  return band ? <BandBadge band={band} /> : <span className="text-xs text-subtle">—</span>
}

export function BandBadge({ band }: { band: Band }) {
  return <Badge tone={band.tone} dot>{band.label}</Badge>
}

export function EvidenceList({ lines }: { lines: Line[] }) {
  return (
    <ul className="mt-3 space-y-1.5">
      {lines.map((line) => {
        const Icon = ICON[line.tone]
        return (
          <li key={line.text} className="flex gap-2 text-[13px] leading-5 text-ink-2">
            <Icon className={cx('mt-0.5 size-4 shrink-0', ICON_TONE[line.tone])} aria-hidden />
            {line.text}
          </li>
        )
      })}
    </ul>
  )
}

/** For calibration and audits: the match weight of each signal in bits, or the rule score and its terms. */
export function WhyDetails({ candidate }: { candidate: Candidate }) {
  const [open, setOpen] = useState(false)
  const weights = f(candidate).match_weight
  return (
    <div className="relative">
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)} className="flex cursor-pointer items-center gap-1 text-xs text-muted hover:text-ink">
        Scores
        <ChevronDown className={cx('size-3 transition-transform', open && 'rotate-180')} aria-hidden />
      </button>
      {open && (
        <div className="absolute right-0 z-20 mt-2 w-80 max-w-[80vw] rounded-xl bg-surface p-3.5 text-xs text-ink-2 shadow-pop">
          <p className="mb-1.5 text-muted">
            Score {candidate.score.toFixed(4)}
            {weights ? ` · ${f(candidate).total_bits?.toFixed(1)} bits of evidence (probabilistic matcher)` : ' (rule matcher)'}
          </p>
          {weights ? (
            <table className="w-full tabular">
              <tbody>
                {weights.map((w) => (
                  <tr key={w.signal}>
                    <td className="py-0.5 pr-2">{w.label}</td>
                    <td className="py-0.5 pr-2 text-muted">{w.level}</td>
                    <td className={cx('py-0.5 text-right font-mono', w.bits > 0 ? 'text-ok' : w.bits < 0 ? 'text-bad' : 'text-subtle')}>
                      {w.bits > 0 ? '+' : ''}
                      {w.bits.toFixed(1)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="font-mono break-words">{candidate.reason}</p>
          )}
        </div>
      )}
    </div>
  )
}
