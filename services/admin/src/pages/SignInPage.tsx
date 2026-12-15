import { ArrowRight, CheckCircle2, CircleAlert, ClipboardCheck, FolderCog, Globe, ShieldCheck } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'
import { Spinner } from '@propdocs/shared/ui/Feedback'

import { useDemoSignIn } from '../api/access'
import { useAuthProviders } from '../api/platform'
import type { DemoRole } from '../api/platform'

const LOGOS: Record<string, string> = { ENTRA: 'Microsoft', GOOGLE: 'Google' }
const ROLE_ICONS: Record<string, LucideIcon> = {
  ADMIN: ShieldCheck, DOCUMENT_MANAGER: FolderCog, REVIEWER: ClipboardCheck, WEBSITE_EDITOR: Globe,
}
const PROMISES = [
  'Nothing reaches the website without a confident match or a person’s approval.',
  'Every decision is recorded under the name of whoever made it.',
  'Each role sees only the work that is theirs.',
]

function RoleCard({ role, busy, onPick }: { role: DemoRole; busy: boolean; onPick: () => void }) {
  const Icon = ROLE_ICONS[role.role] ?? ShieldCheck
  return (
    <button
      type="button"
      onClick={onPick}
      disabled={busy}
      className="group flex w-full items-start gap-4 rounded-2xl bg-surface p-4 text-left shadow-card transition hover:-translate-y-0.5 hover:shadow-pop disabled:opacity-60"
    >
      <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-primary-soft text-primary transition group-hover:bg-primary group-hover:text-white">
        <Icon className="size-5" aria-hidden />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center justify-between gap-2">
          <span className="font-medium text-ink">{role.label}</span>
          {busy ? <Spinner className="size-4" /> : <ArrowRight className="size-4 text-subtle transition group-hover:translate-x-0.5 group-hover:text-primary" aria-hidden />}
        </span>
        <span className="mt-0.5 block text-sm leading-5 text-muted">{role.summary}</span>
        <span className="mt-1.5 block text-xs text-subtle">Signs in as {role.name} · {role.email}</span>
      </span>
    </button>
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
    <div className="grid min-h-full lg:grid-cols-[0.9fr_1.1fr]">
      <div className="relative hidden overflow-hidden bg-night p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(40rem_24rem_at_0%_100%,rgb(192_97_43/0.3),transparent_60%),radial-gradient(30rem_20rem_at_100%_0%,rgb(31_78_121/0.5),transparent_60%)]" />
        <div className="relative flex items-center gap-3">
          <span className="flex size-9 items-center justify-center rounded-lg bg-white/10 ring-1 ring-white/15">
            <svg viewBox="0 0 32 32" className="size-5" aria-hidden>
              <path d="M9 6h9.5a7 7 0 0 1 0 14H14v6H9zm5 5v4h4.5a2 2 0 0 0 0-4z" fill="currentColor" />
            </svg>
          </span>
          <span className="leading-tight">
            <span className="block text-lg font-medium">PropDocs</span>
            <span className="block text-xs text-white/50">Northgate Industrial · document console</span>
          </span>
        </div>
        <div className="relative max-w-lg">
          <h1 className="font-display text-4xl leading-tight font-medium tracking-tight">
            The right document, on the right building, checked before anyone sees it.
          </h1>
          <ul className="mt-8 space-y-3">
            {PROMISES.map((line) => (
              <li key={line} className="flex gap-3 text-white/75">
                <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-copper" aria-hidden /> {line}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-white/40">Demonstration build · fictional brand · synthetic documents</p>
      </div>

      <div className="flex items-center justify-center bg-canvas p-6 sm:p-10">
        <div className="w-full max-w-lg">
          <h2 className="text-2xl font-medium tracking-tight text-ink">Sign in</h2>
          <p className="mt-1 text-sm text-muted">
            {demoRoles.length ? 'Choose a role to try the console as that person.' : 'Use your work account.'}
          </p>

          {params.get('signed_out') && !error && (
            <p className="mt-5 flex items-center gap-2 rounded-xl bg-ok-soft p-3 text-sm text-ok ring-1 ring-ok/20" role="status">
              <CheckCircle2 className="size-4 shrink-0" /> You have signed out.
            </p>
          )}
          {error && (
            <p className="mt-5 flex items-start gap-2 rounded-xl bg-bad-soft p-3 text-sm text-bad ring-1 ring-bad/20" role="alert">
              <CircleAlert className="mt-0.5 size-4 shrink-0" /> {error}
            </p>
          )}

          {!providers.data && <div className="mt-8"><Spinner /></div>}

          {demoRoles.length > 0 && (
            <div className="mt-6 space-y-3">
              {demoRoles.map((role) => (
                <RoleCard
                  key={role.role}
                  role={role}
                  busy={demo.isPending && demo.variables === role.role}
                  onPick={() => demo.mutate(role.role, { onSuccess: () => navigate('/', { replace: true }) })}
                />
              ))}
              <p className="px-1 text-xs leading-5 text-subtle">
                Demo sign-in is switched on for this local demo only. In a real deployment people sign in with their
                company account and an administrator gives them a role.
              </p>
            </div>
          )}

          {providers.data && (
            <div className={cx(demoRoles.length > 0 && 'mt-8 border-t border-line pt-6')}>
              {demoRoles.length > 0 && <p className="mb-3 text-sm font-medium text-ink-2">Or use your company account</p>}
              <div className="space-y-3">
                {sso.map((p) => (
                  <a
                    key={p.id}
                    href={`/api/auth/login/${p.id.toLowerCase()}`}
                    className="flex h-12 items-center justify-between rounded-xl bg-surface px-4 font-medium text-ink shadow-card transition hover:ring-primary/40"
                  >
                    Continue with {LOGOS[p.id] ?? p.name}
                    <ArrowRight className="size-4 text-subtle" />
                  </a>
                ))}
                {sso.length === 0 && (
                  <p className="rounded-xl bg-surface p-4 text-sm text-muted shadow-card">
                    Company sign-in (Microsoft or Google) is not set up yet. An administrator can turn it on in Settings.
                  </p>
                )}
              </div>
            </div>
          )}

          {providers.data && !providers.data.sign_in_required && (
            <Link to="/" className="mt-6 inline-block text-sm text-muted hover:text-ink">
              Continue without signing in →
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}
