const ACTOR_STORAGE_KEY = 'pdr.actor'
export const DEFAULT_ACTOR = 'reviewer@northgate.example'

export function currentActor(): string {
  return localStorage.getItem(ACTOR_STORAGE_KEY) ?? DEFAULT_ACTOR
}

export function setActor(actor: string): void {
  localStorage.setItem(ACTOR_STORAGE_KEY, actor)
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type QueryValue = string | number | boolean | undefined | null | (string | number)[]

export function toQuery(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    if (Array.isArray(value)) value.forEach((v) => search.append(key, String(v)))
    else search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', 'X-Actor': currentActor(), ...init?.headers },
  })
  if (!response.ok) {
    let detail = response.statusText || `Request failed (${response.status})`
    try {
      const body = (await response.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(response.status, detail)
  }
  return (await response.json()) as T
}

export const postJson = <T>(path: string, body: unknown): Promise<T> =>
  apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body) })

/** A name for one intention: keep it while someone presses the same button again after an error. */
export const newRequestKey = (): string =>
  [...crypto.getRandomValues(new Uint8Array(16))].map((n) => n.toString(16).padStart(2, '0')).join('')

const RETRY_AFTER_MS = [500, 2_000]
// 409 is "the first one is still being worked on"; the others come from a server that is restarting.
const WORTH_REPEATING = [409, 502, 503, 504]

/**
 * A POST that creates something, safe to repeat. A lost connection leaves the browser not knowing whether it worked,
 * so it asks again with the same key, and the server gives the first answer instead of creating a second one.
 */
export async function postOnce<T>(path: string, body: unknown, key: string = newRequestKey()): Promise<T> {
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body), headers: { 'Idempotency-Key': key } })
    } catch (error) {
      const again = !(error instanceof ApiError) || WORTH_REPEATING.includes(error.status)
      if (!again || attempt >= RETRY_AFTER_MS.length) throw error
      await new Promise((resolve) => window.setTimeout(resolve, RETRY_AFTER_MS[attempt]))
    }
  }
}
