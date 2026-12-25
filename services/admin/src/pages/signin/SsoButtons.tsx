import { Clock, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { ProviderMark } from '../../components/platform/ProviderMark'

interface Provider { id: string; name: string; product: string; asked: string }

// Both are always offered: people look for their company's button, and an explanation beats a missing one.
const PROVIDERS: Provider[] = [
  { id: 'ENTRA', name: 'Microsoft', product: 'Microsoft Entra ID', asked: 'Continue with Microsoft' },
  { id: 'GOOGLE', name: 'Google', product: 'Google Workspace', asked: 'Continue with Google' },
]

// The general ones have no brand to look for, so they are offered only where they work.
const GENERAL: Provider[] = [
  { id: 'OIDC', name: 'single sign-on', product: 'OpenID Connect', asked: 'Continue with single sign-on' },
  { id: 'SAML', name: 'your company', product: 'SAML', asked: 'Continue with your company account' },
]

const BUTTON = 'flex h-11 w-full items-center justify-center gap-3 rounded-xl bg-surface text-[15px] font-medium text-ink shadow-card ring-1 ring-line transition hover:bg-hover focus-visible:ring-2 focus-visible:ring-primary focus-visible:outline-none'

function NotSetUp({ provider, hasDemo, onClose }: { provider: Provider | null; hasDemo: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (provider && !d.open) d.showModal()
    if (!provider && d.open) d.close()
  }, [provider])
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="sso-title" aria-describedby="sso-desc"
      onClick={(e) => { if (e.target === ref.current) onClose() }}
      className="m-auto w-[calc(100%-2rem)] max-w-[400px] rounded-2xl bg-surface p-0 text-ink shadow-pop backdrop:bg-ink/30 backdrop:backdrop-blur-[2px]">
      {provider && (
        <div className="relative p-6 text-center">
          <button type="button" onClick={onClose} aria-label="Close" className="absolute top-3 right-3 rounded-lg p-1.5 text-subtle hover:bg-hover hover:text-ink">
            <X className="size-4" />
          </button>
          <span className="relative mx-auto inline-flex size-14 items-center justify-center rounded-2xl bg-surface shadow-card ring-1 ring-line">
            <ProviderMark id={provider.id} />
            <span className="absolute -right-1.5 -bottom-1.5 inline-flex size-6 items-center justify-center rounded-full bg-warn-soft text-warn ring-2 ring-surface">
              <Clock className="size-3" aria-hidden />
            </span>
          </span>
          <h2 id="sso-title" className="mt-4 text-lg font-medium">{provider.name} sign-in isn't set up yet</h2>
          <p id="sso-desc" className="mt-2 text-sm leading-6 text-muted">
            {provider.product} is not connected to this console yet. An administrator can turn it on in Settings, under
            Sign-in.{hasDemo && ' Until then, use one of the demo accounts.'}
          </p>
          <button type="button" onClick={onClose}
            className="mt-6 inline-flex h-10 w-full items-center justify-center rounded-xl bg-primary text-sm font-medium text-white hover:bg-primary/90">
            {hasDemo ? 'Use a demo account' : 'Close'}
          </button>
        </div>
      )}
    </dialog>
  )
}

/** Company sign-in buttons. A configured provider starts sign-in; one that isn't explains who can switch it on. */
export function SsoButtons({ enabled, hasDemo }: { enabled: string[]; hasDemo: boolean }) {
  const [pending, setPending] = useState<string | null>(null)
  const [notSetUp, setNotSetUp] = useState<Provider | null>(null)
  return (
    <>
      <ul className="space-y-2.5">
        {[...PROVIDERS, ...GENERAL.filter((p) => enabled.includes(p.id))].map((p) => (
          <li key={p.id}>
            {enabled.includes(p.id) ? (
              <a href={`/api/auth/login/${p.id.toLowerCase()}`} onClick={() => setPending(p.id)} aria-busy={pending === p.id} className={BUTTON}>
                <ProviderMark id={p.id} className="size-[18px]" /> {pending === p.id ? `Opening ${p.name}…` : p.asked}
              </a>
            ) : (
              <button type="button" onClick={() => setNotSetUp(p)} aria-haspopup="dialog" className={BUTTON}>
                <ProviderMark id={p.id} className="size-[18px]" /> {p.asked}
              </button>
            )}
          </li>
        ))}
      </ul>
      <NotSetUp provider={notSetUp} hasDemo={hasDemo} onClose={() => setNotSetUp(null)} />
    </>
  )
}
