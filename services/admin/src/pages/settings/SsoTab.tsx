import { ChevronDown, ExternalLink, FlaskConical, Power, ShieldAlert } from 'lucide-react'
import { useEffect, useState } from 'react'

import { cx } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { ProviderView, TestResult } from '../../api/platform'
import { useIdentity, useSaveProvider, useTestProvider } from '../../api/platform'
import { CheckList, ConfigFields, CopyField } from '../../components/platform/ConfigForm'

function ProviderLogo({ id }: { id: string }) {
  if (id === 'ENTRA') {
    return (
      <svg viewBox="0 0 24 24" className="size-5" aria-hidden>
        <rect x="2" y="2" width="9.5" height="9.5" fill="#f25022" />
        <rect x="12.5" y="2" width="9.5" height="9.5" fill="#7fba00" />
        <rect x="2" y="12.5" width="9.5" height="9.5" fill="#00a4ef" />
        <rect x="12.5" y="12.5" width="9.5" height="9.5" fill="#ffb900" />
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 24 24" className="size-5" aria-hidden>
      <path fill="#4285f4" d="M22.5 12.2c0-.8-.1-1.5-.2-2.2H12v4.2h5.9a5 5 0 0 1-2.2 3.3v2.7h3.5c2.1-1.9 3.3-4.7 3.3-8z" />
      <path fill="#34a853" d="M12 23c3 0 5.5-1 7.3-2.7l-3.5-2.7c-1 .7-2.3 1.1-3.8 1.1-2.9 0-5.4-2-6.3-4.6H2.1v2.8A11 11 0 0 0 12 23z" />
      <path fill="#fbbc05" d="M5.7 14.1a6.6 6.6 0 0 1 0-4.2V7.1H2.1a11 11 0 0 0 0 9.8z" />
      <path fill="#ea4335" d="M12 5.4c1.6 0 3.1.6 4.2 1.7l3.1-3.1A11 11 0 0 0 2.1 7.1l3.6 2.8C6.6 7.4 9.1 5.4 12 5.4z" />
    </svg>
  )
}

function ProviderCard({ provider }: { provider: ProviderView }) {
  const [config, setConfig] = useState(provider.config)
  const [secret, setSecret] = useState('')
  const [result, setResult] = useState<TestResult | null>(provider.last_test)
  const [open, setOpen] = useState(false)
  const save = useSaveProvider()
  const test = useTestProvider()
  const toast = useToast()
  useEffect(() => {
    setConfig(provider.config)
  }, [provider.config])

  const body = (enabled: boolean) => ({ enabled, config, secret: secret.trim() ? secret : null })
  const dirty = secret.trim() !== '' || JSON.stringify(config) !== JSON.stringify(provider.config)

  const persist = (enabled: boolean, message: string) =>
    save.mutate(
      { id: provider.id, body: body(enabled) },
      {
        onSuccess: () => {
          setSecret('')
          toast.push('ok', message)
        },
        onError: (error) => toast.push('bad', 'Not saved', error.message),
      },
    )

  return (
    <Card className="overflow-hidden rounded-xl">
      <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open}
        className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-hover">
        <span className="flex size-9 items-center justify-center rounded-lg bg-canvas shadow-card">
          <ProviderLogo id={provider.id} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-medium text-ink">{provider.name}</span>
          <span className="block truncate text-xs text-muted">OpenID Connect with PKCE</span>
        </span>
        {provider.enabled ? <Badge tone="ok" dot>Sign-in on</Badge> : <Badge>Off</Badge>}
        <ChevronDown className={cx('size-4 text-subtle transition-transform', open && 'rotate-180')} aria-hidden />
      </button>
      {open && (
      <div className="grid gap-6 border-t border-line px-4 py-4 lg:grid-cols-[1fr_280px]">
        <div className="space-y-5">
          <ConfigFields
            fields={provider.fields}
            values={config}
            secret={secret}
            secretHint={provider.secret_hint}
            onChange={(key, value) => setConfig((c) => ({ ...c, [key]: value }))}
            onSecret={setSecret}
          />
          {!provider.secret_readable && (
            <p className="flex items-center gap-2 text-sm text-warn">
              <ShieldAlert className="size-4" /> The stored secret was encrypted with another key. Enter it again.
            </p>
          )}
          <CheckList result={result} />
          <div className="flex flex-wrap gap-2 border-t border-line pt-5">
            <Button
              icon={<FlaskConical className="size-4" />}
              loading={test.isPending}
              onClick={() =>
                test.mutate(
                  { id: provider.id, body: body(provider.enabled) },
                  { onSuccess: setResult, onError: (error) => toast.push('bad', 'Test could not run', error.message) },
                )
              }
            >
              Test connection
            </Button>
            <Button variant="secondary" disabled={!dirty} loading={save.isPending} onClick={() => persist(provider.enabled, 'Settings saved')}>
              Save
            </Button>
            {provider.enabled ? (
              <Button variant="danger" icon={<Power className="size-4" />} onClick={() => persist(false, `${provider.name} sign-in turned off`)}>
                Turn off
              </Button>
            ) : (
              <Button variant="primary" icon={<Power className="size-4" />} onClick={() => persist(true, `${provider.name} sign-in is on`)}>
                Turn on sign-in
              </Button>
            )}
          </div>
        </div>
        <aside className="space-y-3">
          <a href={provider.docs_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
            Setup guide <ExternalLink className="size-3.5" aria-hidden />
          </a>
          <CopyField label="Redirect URI (register this with the app)" value={provider.redirect_uri} />
          <div className="rounded-xl bg-canvas p-4 shadow-card">
            <p className="text-xs font-medium tracking-wide text-muted uppercase">Steps</p>
            <ol className="mt-2 space-y-2 text-sm text-ink-2">
              {provider.setup_steps.map((step, i) => (
                <li key={step} className="flex gap-2">
                  <span className="font-mono text-xs text-subtle">{i + 1}.</span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          </div>
          <p className="text-xs leading-5 text-muted">
            Secrets are encrypted at rest and never sent back to the browser. Test connection proves the client ID and
            secret against the directory without signing anyone in.
          </p>
        </aside>
      </div>
      )}
    </Card>
  )
}

export function SsoTab() {
  const identity = useIdentity()
  if (!identity.data) return null
  return (
    <div className="max-w-4xl space-y-3">
      {identity.data.dev_secret_key && (
        <div className="flex items-start gap-3 rounded-xl bg-warn-soft p-4 text-sm text-warn ring-1 ring-warn/25">
          <ShieldAlert className="mt-0.5 size-4 shrink-0" />
          <p>
            This deployment uses the development <code className="font-mono">PDR_SECRET_KEY</code>. Set a random value before
            storing production secrets: they are encrypted with it.
          </p>
        </div>
      )}
      {identity.data.providers.map((provider) => (
        <ProviderCard key={provider.id} provider={provider} />
      ))}
    </div>
  )
}
