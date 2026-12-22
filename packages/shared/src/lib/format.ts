export const NUMBER_FORMAT = new Intl.NumberFormat('en-US')
const COMPACT_FORMAT = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(' ')
}

export function titleCase(value: string): string {
  return value
    .toLowerCase()
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ')
}

export const formatNumber = (value: number): string => NUMBER_FORMAT.format(value)
export const formatCompact = (value: number): string => COMPACT_FORMAT.format(value)
export const formatSqft = (value: number): string => `${NUMBER_FORMAT.format(value)} SF`
/** A measurement the master list may not have: "—" instead of a misleading zero. */
export const formatKnown = (value: number, unit = ''): string => (value > 0 ? `${NUMBER_FORMAT.format(value)}${unit}` : '—')
export const formatYear = (year: number): string => (year > 0 ? String(year) : '—')

/** "Seattle, WA 98103", leaving out whatever is missing. */
export function formatPlace(place: { city: string; state?: string | null; zipcode: string }): string {
  return [place.city, [place.state, place.zipcode].filter(Boolean).join(' ')].filter(Boolean).join(', ')
}

export const formatPercent = (value: number, digits = 0): string => `${(value * 100).toFixed(digits)}%`

export function formatScore(score: number | null | undefined): string {
  return score === null || score === undefined ? '—' : score.toFixed(2)
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function parseIso(iso: string): Date {
  return new Date(iso.endsWith('Z') || /[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
}

export function formatDateTime(iso: string): string {
  return parseIso(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function formatRelative(iso: string | null | undefined): string {
  if (!iso) return 'never'
  const seconds = Math.round((Date.now() - parseIso(iso).getTime()) / 1000)
  if (seconds < 45) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} h ago`
  return `${Math.round(hours / 24)} d ago`
}

export function formatMinutes(minutes: number): string {
  if (minutes < 1) return '< 1 min'
  if (minutes < 60) return `${Math.round(minutes)} min`
  if (minutes < 60 * 24) return `${(minutes / 60).toFixed(1)} h`
  return `${(minutes / 1440).toFixed(1)} d`
}
