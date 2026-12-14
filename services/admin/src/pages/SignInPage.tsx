import { ArrowRight, CircleAlert, ShieldCheck } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'

import { Spinner } from '@propdocs/shared/ui/Feedback'

import { useAuthProviders } from '../api/platform'

const LOGOS: Record<string, string> = { ENTRA: 'Microsoft', GOOGLE: 'Google' }

export function SignInPage() {
  const [params] = useSearchParams()
  const providers = useAuthProviders()
  const error = params.get('error')
  return (
    <div className="grid min-h-full lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden bg-night p-14 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(40rem_24rem_at_0%_100%,rgb(192_97_43/0.3),transparent_60%)]" />
        <div className="relative flex items-center gap-3">
          <svg viewBox="0 0 32 32" className="size-9" aria-hidden>
            <rect width="32" height="32" rx="7" fill="#1f4e79" />
            <path d="M10 8h8a6 6 0 0 1 0 12h-4v4h-4zm4 4v4h4a2 2 0 0 0 0-4z" fill="#fff" />
          </svg>
          <span className="text-lg font-medium">PropDocs</span>
        </div>
        <div className="relative max-w-lg">
          <h1 className="font-display text-4xl leading-tight font-medium tracking-tight">
            Every published document has a calibrated match or a person behind it.
          </h1>
          <p className="mt-4 text-white/65">Sign in with your organisation account. Your directory decides who gets in; every decision is recorded under your name.</p>
        </div>
        <p className="relative text-xs text-white/40">Northgate Industrial · Resolver console</p>
      </div>

      <div className="flex items-center justify-center bg-canvas p-8">
        <div className="w-full max-w-sm">
          <div className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary">
            <ShieldCheck className="size-5" />
          </div>
          <h2 className="mt-5 text-2xl font-medium tracking-tight text-ink">Sign in to the console</h2>
          <p className="mt-1 text-sm text-muted">Use your work account.</p>
          {error && (
            <p className="mt-5 flex items-start gap-2 rounded-lg bg-bad-soft p-3 text-sm text-bad ring-1 ring-bad/20" role="alert">
              <CircleAlert className="mt-0.5 size-4 shrink-0" /> {error}
            </p>
          )}
          <div className="mt-6 space-y-3">
            {!providers.data && <Spinner />}
            {providers.data?.providers.map((p) => (
              <a
                key={p.id}
                href={`/api/auth/login/${p.id.toLowerCase()}`}
                className="flex h-12 items-center justify-between rounded-xl bg-surface px-4 font-medium text-ink shadow-card transition hover:ring-primary/40"
              >
                Continue with {LOGOS[p.id] ?? p.name}
                <ArrowRight className="size-4 text-subtle" />
              </a>
            ))}
            {providers.data && providers.data.providers.length === 0 && (
              <div className="rounded-xl bg-surface p-4 text-sm text-muted shadow-card">
                Single sign-on is not configured yet.{' '}
                {!providers.data.sign_in_required && (
                  <Link to="/settings" className="font-medium text-primary hover:underline">
                    Set it up in Settings
                  </Link>
                )}
              </div>
            )}
          </div>
          {providers.data && !providers.data.sign_in_required && (
            <Link to="/" className="mt-6 inline-block text-sm text-muted hover:text-ink">
              Continue in demo mode →
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}
