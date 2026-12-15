import { Clock, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { ReactElement } from 'react'

function MicrosoftMark() {
  return (
    <svg viewBox="0 0 16 16" className="size-[18px]" aria-hidden>
      <path fill="#f25022" d="M1 1h6.5v6.5H1z" /><path fill="#7fba00" d="M8.5 1H15v6.5H8.5z" />
      <path fill="#00a4ef" d="M1 8.5h6.5V15H1z" /><path fill="#ffb900" d="M8.5 8.5H15V15H8.5z" />
    </svg>
  )
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="size-[18px]" aria-hidden>
      <path fill="#4285F4" d="M45.1 24.5c0-1.6-.1-3.1-.4-4.5H24v8.5h11.8a10 10 0 0 1-4.4 6.6v5.5h7.1c4.2-3.8 6.6-9.5 6.6-16.1z" />
      <path fill="#34A853" d="M24 46c5.9 0 10.9-2 14.5-5.3l-7.1-5.5c-2 1.3-4.5 2.1-7.4 2.1-5.7 0-10.6-3.9-12.3-9.1H4.4v5.7A22 22 0 0 0 24 46z" />
      <path fill="#FBBC05" d="M11.7 28.2a13.2 13.2 0 0 1 0-8.4v-5.7H4.4a22 22 0 0 0 0 19.8z" />
      <path fill="#EA4335" d="M24 10.7c3.2 0 6.1 1.1 8.4 3.3l6.3-6.3A22 22 0 0 0 4.4 14.1l7.3 5.7c1.7-5.2 6.6-9.1 12.3-9.1z" />
    </svg>
  )
}

interface Provider { id: 'ENTRA' | 'GOOGLE'; name: string; product: string; mark: () => ReactElement }

// Both are always offered: people look for their company's button, and an explanation beats a missing one.
const PROVIDERS: Provider[] = [
  { id: 'ENTRA', name: 'Microsoft', product: 'Microsoft Entra ID', mark: MicrosoftMark },
  { id: 'GOOGLE', name: 'Google', product: 'Google Workspace', mark: GoogleMark },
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
  const Mark = provider?.mark
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="sso-title" aria-describedby="sso-desc"
      onClick={(e) => { if (e.target === ref.current) onClose() }}
      className="m-auto w-[calc(100%-2rem)] max-w-[400px] rounded-2xl bg-surface p-0 text-ink shadow-pop backdrop:bg-ink/30 backdrop:backdrop-blur-[2px]">
      {provider && Mark && (
        <div className="relative p-6 text-center">
          <button type="button" onClick={onClose} aria-label="Close" className="absolute top-3 right-3 rounded-lg p-1.5 text-subtle hover:bg-hover hover:text-ink">
            <X className="size-4" />
          </button>
          <span className="relative mx-auto inline-flex size-14 items-center justify-center rounded-2xl bg-surface shadow-card ring-1 ring-line">
            <Mark />
            <span className="absolute -right-1.5 -bottom-1.5 inline-flex size-6 items-center justify-center rounded-full bg-warn-soft text-warn ring-2 ring-surface">
              <Clock className="size-3" aria-hidden />
            </span>
          </span>
          <h2 id="sso-title" className="mt-4 text-lg font-medium">{provider.name} sign-in isn't set up yet</h2>
          <p id="sso-desc" className="mt-2 text-sm leading-6 text-muted">
            Northgate hasn't connected {provider.product} to the console yet. Ask your administrator to turn it on in
            Settings → Sign-in.{hasDemo && ' Until then, use one of the demo accounts.'}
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
        {PROVIDERS.map((p) => (
          <li key={p.id}>
            {enabled.includes(p.id) ? (
              <a href={`/api/auth/login/${p.id.toLowerCase()}`} onClick={() => setPending(p.id)} aria-busy={pending === p.id} className={BUTTON}>
                <p.mark /> {pending === p.id ? `Opening ${p.name}…` : `Continue with ${p.name}`}
              </a>
            ) : (
              <button type="button" onClick={() => setNotSetUp(p)} aria-haspopup="dialog" className={BUTTON}>
                <p.mark /> Continue with {p.name}
              </button>
            )}
          </li>
        ))}
      </ul>
      <NotSetUp provider={notSetUp} hasDemo={hasDemo} onClose={() => setNotSetUp(null)} />
    </>
  )
}
