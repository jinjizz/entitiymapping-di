import { apiFetch } from '@propdocs/shared/api/client'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

/** Editable words of the site, as published from the console's website editor. */
export interface SiteContent {
  home: {
    hero: { eyebrow: string; headline: string; subhead: string; search_placeholder: string }
    pillars: { title: string; items: { title: string; body: string }[] }
    markets: { title: string; intro: string }
    cta: { title: string; body: string; button: string }
  }
  property: {
    documents: { verified_badge: string; empty_title: string; empty_body: string }
    leasing: { title: string; body: string; button: string }
  }
  company: {
    contact: { email: string; phone: string; office: string; hours: string }
    footer: { blurb: string; notice: string }
  }
}

const PREVIEW_MESSAGE = 'pdr-site-preview'
// Only the console may drive a preview. Draft content never travels through the public API.
const ADMIN_ORIGINS = new Set(
  (import.meta.env.VITE_ADMIN_ORIGINS ?? 'http://localhost:8081,http://127.0.0.1:8081,http://localhost:5174,http://127.0.0.1:5174')
    .split(',')
    .map((o: string) => o.trim()),
)

export const IS_PREVIEW =
  typeof window !== 'undefined' && window.self !== window.top && new URLSearchParams(window.location.search).has('preview')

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
    window.parent.postMessage({ type: 'pdr-site-preview-ready' }, '*')
    return () => window.removeEventListener('message', onMessage)
  }, [live.data])

  return draft ?? live.data
}
