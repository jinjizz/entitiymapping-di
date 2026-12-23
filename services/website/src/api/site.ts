import { apiFetch } from '@propdocs/shared/api/client'
import { useQuery } from '@tanstack/react-query'
import { useCallback, useEffect, useState } from 'react'

import { formatNumber } from '@propdocs/shared/lib/format'

import { useFacets } from './hooks'

/** Editable words of the site, as published from the console's website editor. */
interface Item {
  title: string
  body: string
}

export interface SiteContent {
  home: {
    hero: { eyebrow: string; headline: string; subhead: string; search_placeholder: string; image: string }
    pillars: { title: string; items: Item[]; image: string; badge: string }
    steps: { items: Item[] }
    markets: { title: string; intro: string }
    cta: { title: string; body: string; button: string; image: string }
  }
  about: {
    hero: { eyebrow: string; headline: string; intro: string; image: string }
    story: { title: string; body: string; image: string }
    figures: { items: { value: string; label: string }[] }
    values: { title: string; items: Item[] }
  }
  contact: {
    hero: { title: string; intro: string }
    form: { title: string; button: string; success_title: string; success_body: string; privacy: string }
  }
  property: {
    documents: { verified_badge: string; empty_title: string; empty_body: string }
    leasing: { title: string; body: string; button: string }
  }
  company: {
    announcement: { text: string; link: string }
    contact: { email: string; phone: string; office: string; hours: string }
    footer: { blurb: string; notice: string }
  }
}

const PREVIEW_MESSAGE = 'pdr-site-preview'
export const IS_PREVIEW =
  typeof window !== 'undefined' && window.self !== window.top && new URLSearchParams(window.location.search).has('preview')

// Only the console may drive a preview; its address is the one set there. Draft content never travels through the
// public API. The local addresses are for development.
export const ADMIN_ORIGINS = new Set(import.meta.env.DEV ? ['http://localhost:5174', 'http://127.0.0.1:5174'] : [])
const CONSOLE_KNOWN = IS_PREVIEW
  ? apiFetch<{ origin: string }>('/api/listings/site/console').then((r) => void ADMIN_ORIGINS.add(r.origin)).catch(() => undefined)
  : Promise.resolve()
/** Tells the console something, once it is known who that is. */
export const tellConsole = (message: object) => void CONSOLE_KNOWN.then(() => window.parent.postMessage(message, '*'))

export function useSiteContent(): SiteContent | undefined {
  const live = useQuery({
    queryKey: ['site-content'],
    queryFn: () => apiFetch<SiteContent>('/api/listings/site'),
    staleTime: 60_000,
  })
  const [draft, setDraft] = useState<SiteContent>()

  useEffect(() => {
    if (!IS_PREVIEW) return
    const onMessage = (event: MessageEvent) => {
      if (!ADMIN_ORIGINS.has(event.origin) || event.data?.type !== PREVIEW_MESSAGE) return
      setDraft((current) => ({ ...(current ?? live.data), ...event.data.content }) as SiteContent)
    }
    window.addEventListener('message', onMessage)
    tellConsole({ type: 'pdr-site-preview-ready' })
    return () => window.removeEventListener('message', onMessage)
  }, [live.data])

  return draft ?? live.data
}

/** Fills {placeholders} in editor text with live figures and contact details, so numbers never go stale. */
export function useFill(): (text: string | undefined) => string {
  const site = useSiteContent()
  const facets = useFacets()
  return useCallback(
    (text: string | undefined) => {
      const values: Record<string, string> = {
        '{buildings}': facets.data ? formatNumber(facets.data.properties) : '—',
        '{markets}': facets.data ? String(facets.data.cities.length) : '—',
        '{documents}': facets.data ? formatNumber(facets.data.published_documents) : '—',
        '{phone}': site?.company.contact.phone ?? '',
        '{email}': site?.company.contact.email ?? '',
      }
      return (text ?? '').replace(/\{(buildings|markets|documents|phone|email)\}/g, (token) => values[token] ?? token)
    },
    [facets.data, site],
  )
}
