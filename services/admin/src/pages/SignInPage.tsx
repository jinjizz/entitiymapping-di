import { ArrowRight, CircleAlert, FileCheck2, ShieldCheck } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { Spinner } from '@propdocs/shared/ui/Feedback'

import { useDemoSignIn } from '../api/access'
import { useAuthProviders } from '../api/platform'
import type { DemoRole } from '../api/platform'
import { SsoButtons } from './signin/SsoButtons'

/* One card: the sign-in form on the left, the company's own buildings on the right. Company accounts come first;
 * the demo accounts are a short list with a clear Sign in button each. */

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'
const initials = (name: string) => name.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase()

function DemoAccount({ role, busy, onPick }: { role: DemoRole; busy: boolean; onPick: () => void }) {
  return (
    <li className="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary-soft text-xs font-medium text-primary" aria-hidden>
        {initials(role.name)}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium text-ink">{role.label}</span>
        <span className="block text-xs leading-5 text-muted">{role.summary}</span>
      </span>
      <button type="button" onClick={onPick} disabled={busy} aria-label={`Sign in as ${role.label}`}
        className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg bg-ink px-3 text-xs font-medium text-white transition hover:bg-ink/85 disabled:cursor-wait disabled:opacity-70">
        {busy ? <Spinner className="size-3.5" /> : <>Sign in <ArrowRight className="size-3.5" aria-hidden /></>}
      </button>
    </li>
  )
}

function Brand({ inverse = false }: { inverse?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className={inverse ? 'flex size-8 items-center justify-center rounded-lg bg-white text-sm font-semibold text-ink'
        : 'flex size-8 items-center justify-center rounded-lg bg-ink text-sm font-semibold text-white'}>N</span>
      <span className={inverse ? 'text-sm font-medium text-white' : 'text-sm font-medium text-ink'}>Northgate Industrial</span>
    </div>
  )
}

/** The right half: a real-looking building and the one promise the console keeps. Decorative only. */
function Showcase() {
  return (
    <div className="relative hidden overflow-hidden rounded-[20px] lg:block" aria-hidden>
      <img src={`${WEBSITE_URL}/images/hero.jpg`} alt="" className="absolute inset-0 size-full object-cover" />
      <div className="absolute inset-0 bg-gradient-to-t from-ink/90 via-ink/40 to-ink/10" />
      <div className="relative flex h-full flex-col justify-between p-10">
        <Brand inverse />
        <div>
          <p className="max-w-md text-[2.1rem] leading-[1.1] font-medium tracking-[-0.02em] text-white">
            Every document on the right building.
          </p>
          <p className="mt-3 max-w-md text-base leading-7 text-white/75">
            Brochures, leases and plans from every shared drive, matched to the property they describe, and checked by a
            person before anything goes public.
          </p>
          <ul className="mt-8 flex flex-wrap gap-2 text-sm text-white">
            <li className="inline-flex items-center gap-2 rounded-full bg-white/12 px-3 py-1.5 ring-1 ring-white/20 backdrop-blur">
              <FileCheck2 className="size-4" /> Most documents file themselves
            </li>
            <li className="inline-flex items-center gap-2 rounded-full bg-white/12 px-3 py-1.5 ring-1 ring-white/20 backdrop-blur">
              <ShieldCheck className="size-4" /> Nothing public without approval
            </li>
          </ul>
        </div>
      </div>
    </div>
  )
}

export function SignInPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const providers = useAuthProviders()
  const demo = useDemoSignIn()
  const error = params.get('error') ?? (demo.error ? demo.error.message : null)
  const demoRoles = providers.data?.demo_roles ?? []
  const enabled = (providers.data?.providers ?? []).map((p) => p.id)

  return (
    <main className="flex min-h-full items-center justify-center bg-canvas p-3 sm:p-6">
      <div className="grid w-full max-w-[1180px] gap-3 rounded-[28px] bg-surface p-3 shadow-pop ring-1 ring-line lg:min-h-[min(720px,calc(100vh-48px))] lg:grid-cols-[440px_minmax(0,1fr)]">
        <section className="flex flex-col px-5 py-6 sm:px-8 sm:py-8">
          <div className="lg:hidden"><Brand /></div>
          <div className="my-auto pt-8 lg:pt-0">
            <h1 className="text-[1.85rem] leading-tight font-medium tracking-[-0.02em] text-ink">Welcome back</h1>
            <p className="mt-1.5 text-sm text-muted">Sign in to the Northgate document console with your work account.</p>

            {params.get('signed_out') && !error && (
              <p className="mt-5 rounded-xl bg-ok-soft px-3 py-2.5 text-sm text-ok" role="status">You have signed out.</p>
            )}
            {error && (
              <p className="mt-5 flex items-start gap-2 rounded-xl bg-bad-soft px-3 py-2.5 text-sm text-bad" role="alert">
                <CircleAlert className="mt-0.5 size-4 shrink-0" /> {error}
              </p>
            )}

            {!providers.data ? <Spinner className="mt-8" /> : (
              <div className="mt-7">
                <SsoButtons enabled={enabled} hasDemo={demoRoles.length > 0} />
              </div>
            )}

            {demoRoles.length > 0 && (
              <section className="mt-7" aria-labelledby="demo-accounts">
                <div className="flex items-center gap-3 text-xs text-subtle">
                  <span className="h-px flex-1 bg-line" /><span id="demo-accounts">or try a demo account</span><span className="h-px flex-1 bg-line" />
                </div>
                <ul className="mt-5 divide-y divide-line">
                  {demoRoles.map((role) => (
                    <DemoAccount key={role.role} role={role} busy={demo.isPending && demo.variables === role.role}
                      onPick={() => demo.mutate(role.role, { onSuccess: () => navigate('/', { replace: true }) })} />
                  ))}
                </ul>
                <p className="mt-5 text-xs leading-5 text-subtle">
                  No password: demo accounts exist on this local build only. In a real deployment people sign in with their
                  company account and an administrator gives them a role.
                </p>
              </section>
            )}

            {providers.data && !providers.data.sign_in_required && (
              <Link to="/" className="mt-6 inline-block text-sm text-muted hover:text-ink">Continue without signing in</Link>
            )}
          </div>
          <p className="pt-8 text-xs text-subtle">Demonstration build · fictional company · synthetic documents</p>
        </section>
        <Showcase />
      </div>
    </main>
  )
}
