/* Where the other parts of PropDocs are, as set in the console (Settings, Configuration) and sent with the session.
 * They are known before any page draws: every page waits for the session first. */

export interface Links {
  website: string
  /** For AI tools; only after signing in. */
  api?: string
  /** The object store's own console, when there is one. */
  storage?: string
}

let known: Links = { website: '' }

export function rememberLinks<T extends { links: Links }>(session: T): T {
  known = { ...known, ...session.links }
  return session
}

/** The public website. During development VITE_WEBSITE_URL points at the local one. */
export const websiteUrl = () => (import.meta.env.VITE_WEBSITE_URL || known.website).replace(/\/$/, '')
export const apiUrl = () => (known.api ?? '').replace(/\/$/, '')
export const storageConsoleUrl = () => known.storage || undefined
