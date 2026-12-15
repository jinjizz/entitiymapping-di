import { CircleAlert } from 'lucide-react'
import type { ReactElement } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { Spinner } from '@propdocs/shared/ui/Feedback'

import { useDemoSignIn } from '../api/access'
import { useAuthProviders } from '../api/platform'
import type { DemoRole } from '../api/platform'

/* One quiet column, the way a work tool signs people in: company account first, demo accounts as a plain list.
 * No marketing on this page; the people who reach it already know why they are here. */

function MicrosoftMark() {
  return (
    <svg viewBox="0 0 16 16" className="size-4" aria-hidden>
      <path fill="#f25022" d="M1 1h6.5v6.5H1z" /><path fill="#7fba00" d="M8.5 1H15v6.5H8.5z" />
      <path fill="#00a4ef" d="M1 8.5h6.5V15H1z" /><path fill="#ffb900" d="M8.5 8.5H15V15H8.5z" />
    </svg>
  )
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="size-4" aria-hidden>
      <path fill="#4285F4" d="M45.1 24.5c0-1.6-.1-3.1-.4-4.5H24v8.5h11.8a10 10 0 0 1-4.4 6.6v5.5h7.1c4.2-3.8 6.6-9.5 6.6-16.1z" />
      <path fill="#34A853" d="M24 46c5.9 0 10.9-2 14.5-5.3l-7.1-5.5c-2 1.3-4.5 2.1-7.4 2.1-5.7 0-10.6-3.9-12.3-9.1H4.4v5.7A22 22 0 0 0 24 46z" />
      <path fill="#FBBC05" d="M11.7 28.2a13.2 13.2 0 0 1 0-8.4v-5.7H4.4a22 22 0 0 0 0 19.8z" />
      <path fill="#EA4335" d="M24 10.7c3.2 0 6.1 1.1 8.4 3.3l6.3-6.3A22 22 0 0 0 4.4 14.1l7.3 5.7c1.7-5.2 6.6-9.1 12.3-9.1z" />
    </svg>
  )
}

const MARKS: Record<string, { name: string; mark: () => ReactElement }> = {
  ENTRA: { name: 'Microsoft', mark: MicrosoftMark },
  GOOGLE: { name: 'Google', mark: GoogleMark },
}

const initials = (name: string) => name.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase()

function DemoAccount({ role, busy, onPick }: { role: DemoRole; busy: boolean; onPick: () => void }) {
  return (
    <li>
      <button
        type="button"
        onClick={onPick}
        disabled={busy}
        className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-hover focus-visible:bg-hover focus-visible:outline-none disabled:opacity-60"
      >
        <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-canvas text-xs font-medium text-ink-2 ring-1 ring-line">
          {initials(role.name)}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm text-ink">
            <span className="font-medium">{role.label}</span>
            <span className="text-subtle"> · {role.name}</span>
          </span>
          <span className="block text-xs leading-5 text-muted">{role.summary}</span>
        </span>
        {busy && <Spinner className="size-4" />}
      </button>
    </li>
  )
}

export function SignInPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const providers = useAuthProviders()
  const demo = useDemoSignIn()
  const error = params.get('error') ?? (demo.error ? demo.error.message : null)
  const demoRoles = providers.data?.demo_roles ?? []
  const sso = providers.data?.providers ?? []

  return (
    <div className="flex min-h-full flex-col bg-canvas">
      <main className="flex flex-1 items-center justify-center px-6 py-16">
        <div className="w-full max-w-sm">
          <div className="flex items-center gap-2.5">
            <span className="flex size-7 items-center justify-center rounded-md bg-ink text-[13px] font-semibold text-white">N</span>
            <span className="text-sm font-medium text-ink">Northgate Industrial</span>
          </div>
          <h1 className="mt-10 text-xl font-medium tracking-tight text-ink">Sign in to the document console</h1>
          <p className="mt-1.5 text-sm text-muted">Use the account you use for email at work.</p>

          {params.get('signed_out') && !error && (
            <p className="mt-6 text-sm text-ink-2" role="status">You have signed out.</p>
          )}
          {error && (
            <p className="mt-6 flex items-start gap-2 text-sm text-bad" role="alert">
              <CircleAlert className="mt-0.5 size-4 shrink-0" /> {error}
            </p>
          )}

          {!providers.data ? <Spinner className="mt-8" /> : (
            <div className="mt-8 space-y-2.5">
              {sso.map((p) => {
                const brand = MARKS[p.id]
                const Mark = brand?.mark
                return (
                  <a
                    key={p.id}
                    href={`/api/auth/login/${p.id.toLowerCase()}`}
                    className="flex h-10 w-full items-center justify-center gap-2.5 rounded-lg bg-surface text-sm font-medium text-ink ring-1 ring-line hover:bg-hover focus-visible:ring-2 focus-visible:ring-primary focus-visible:outline-none"
                  >
                    {Mark && <Mark />} Continue with {brand?.name ?? p.name}
                  </a>
                )
              })}
              {sso.length === 0 && (
                <p className="text-sm leading-6 text-muted">
                  Company sign-in is not set up yet. An administrator turns on Microsoft or Google sign-in in Settings.
                </p>
              )}
            </div>
          )}

          {demoRoles.length > 0 && (
            <section className="mt-10" aria-labelledby="demo-accounts">
              <div className="flex items-baseline justify-between">
                <h2 id="demo-accounts" className="text-xs font-medium tracking-wide text-muted uppercase">Demo accounts</h2>
                <span className="text-xs text-subtle">no password</span>
              </div>
              <ul className="mt-2.5 divide-y divide-line overflow-hidden rounded-lg bg-surface ring-1 ring-line">
                {demoRoles.map((role) => (
                  <DemoAccount
                    key={role.role}
                    role={role}
                    busy={demo.isPending && demo.variables === role.role}
                    onPick={() => demo.mutate(role.role, { onSuccess: () => navigate('/', { replace: true }) })}
                  />
                ))}
              </ul>
              <p className="mt-3 text-xs leading-5 text-subtle">
                Switched on for this local demo only. In a real deployment people use their company account and an
                administrator gives them a role.
              </p>
            </section>
          )}

          {providers.data && !providers.data.sign_in_required && (
            <Link to="/" className="mt-8 inline-block text-sm text-muted hover:text-ink">Continue without signing in</Link>
          )}
        </div>
      </main>
      <footer className="px-6 pb-6 text-center text-xs text-subtle">Demonstration build · fictional company · synthetic documents</footer>
    </div>
  )
}
