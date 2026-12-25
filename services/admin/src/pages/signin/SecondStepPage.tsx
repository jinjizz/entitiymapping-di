import { CircleAlert, Copy, Download, ShieldCheck } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'

import { Button } from '@propdocs/shared/ui/Button'
import { Spinner } from '@propdocs/shared/ui/Feedback'
import { Input } from '@propdocs/shared/ui/Form'

import { useBeginSecondStep, useSecondStep } from '../../api/people'
import { useMe } from '../../api/platform'

/* The second step: a code from an authenticator app. People meet it after the company sign-in when the directory did
 * not check one itself, or come here from their own menu to set an app up. Recovery codes are shown once. */

/** Shown in groups of four, the way authenticator apps ask for it. */
const grouped = (secret: string) => secret.match(/.{1,4}/g)?.join(' ') ?? secret

function CodeForm({ label, allowRecovery, onDone }: { label: string; allowRecovery: boolean; onDone: (recovery: string[]) => void }) {
  const [code, setCode] = useState('')
  const [recovery, setRecovery] = useState(false)
  const send = useSecondStep()
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => input.current?.focus(), [recovery])

  const submit = (event: FormEvent) => {
    event.preventDefault()
    send.mutate(code, {
      onSuccess: (r) => onDone(r.recovery_codes ?? []),
      onError: () => { setCode(''); input.current?.focus() },
    })
  }
  return (
    <form onSubmit={submit}>
      <label htmlFor="code" className="text-sm font-medium text-ink">{recovery ? 'Recovery code' : label}</label>
      <Input id="code" ref={input} value={code} onChange={(e) => setCode(e.target.value)} disabled={send.isPending} required
        inputMode={recovery ? 'text' : 'numeric'} autoComplete="one-time-code" spellCheck={false} maxLength={recovery ? 24 : 7}
        aria-describedby={send.isError ? 'code-error' : undefined} aria-invalid={send.isError}
        placeholder={recovery ? 'ABCD-EFGH-IJKL-MNOP' : '123 456'} className="mt-1.5 h-12 text-center font-mono text-lg tracking-[0.12em]" />
      {send.isError && (
        <p id="code-error" role="alert" className="mt-2 flex items-start gap-2 text-sm text-bad"><CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden /> <span className="first-letter:uppercase">{send.error.message}</span></p>
      )}
      <Button type="submit" variant="primary" size="lg" loading={send.isPending} className="mt-4 w-full">Continue</Button>
      {allowRecovery && (
        <button type="button" onClick={() => { setRecovery((r) => !r); setCode(''); send.reset() }} className="mt-4 cursor-pointer text-sm font-medium text-primary hover:underline">
          {recovery ? 'Use the app instead' : 'Lost your phone? Use a recovery code'}
        </button>
      )}
    </form>
  )
}

function SetUp({ onDone }: { onDone: (recovery: string[]) => void }) {
  const { mutate, data, error } = useBeginSecondStep()
  const asked = useRef(false)
  useEffect(() => {
    if (asked.current) return // once: asking again would replace the secret someone is scanning
    asked.current = true
    mutate()
  }, [mutate])
  if (error) return <p role="alert" className="mt-6 text-sm text-bad">{error.message}</p>
  if (!data) return <Spinner className="mt-8" />
  return (
    <ol className="mt-6 space-y-6 text-sm text-ink-2">
      <li>
        <p><span className="font-medium text-ink">1. Scan this</span> with an authenticator app, such as Microsoft Authenticator, Google Authenticator or 1Password.</p>
        <img src={data.qr} alt="QR code for your authenticator app" className="mx-auto mt-3 size-44 rounded-xl shadow-card" />
        <details className="mt-3">
          <summary className="cursor-pointer text-[13px] font-medium text-primary">Cannot scan it?</summary>
          <p className="mt-1.5 text-[13px] text-muted">Type this into the app. Choose “time based”.</p>
          <code className="mt-1 block font-mono text-[13px] break-all text-ink">{grouped(data.secret)}</code>
        </details>
      </li>
      <li><CodeForm label="2. Type the code it shows" allowRecovery={false} onDone={onDone} /></li>
    </ol>
  )
}

function RecoveryCodes({ codes, onContinue }: { codes: string[]; onContinue: () => void }) {
  const [kept, setKept] = useState(false)
  const text = codes.join('\n')
  const file = `data:text/plain;charset=utf-8,${encodeURIComponent(`PropDocs recovery codes. Each works once.\n\n${text}\n`)}`
  return (
    <>
      <p className="mt-2 text-sm text-muted">If you lose your phone, one of these gets you in. Each works once. They are not shown again.</p>
      <ul className="mt-5 grid grid-cols-1 gap-x-6 gap-y-1.5 rounded-xl bg-canvas p-4 font-mono text-xs whitespace-nowrap text-ink shadow-card sm:grid-cols-2">
        {codes.map((c) => <li key={c}>{c}</li>)}
      </ul>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button size="sm" icon={<Copy className="size-4" />} onClick={() => { void navigator.clipboard.writeText(text); setKept(true) }}>Copy</Button>
        <a href={file} download="propdocs-recovery-codes.txt" onClick={() => setKept(true)}
          className="pressable inline-flex h-8 items-center gap-1.5 rounded-full bg-surface px-3 text-sm font-medium text-ink shadow-bevel hover:bg-hover">
          <Download className="size-4" aria-hidden /> Download
        </a>
      </div>
      <label className="mt-6 flex cursor-pointer items-center gap-2.5 text-sm text-ink-2">
        <input type="checkbox" checked={kept} onChange={(e) => setKept(e.target.checked)} className="size-4 accent-primary" />
        I have stored them somewhere safe
      </label>
      <Button variant="primary" size="lg" disabled={!kept} onClick={onContinue} className="mt-4 w-full">Open PropDocs</Button>
    </>
  )
}

export function SecondStepPage() {
  const me = useMe()
  const navigate = useNavigate()
  // What this visit is for, decided once: finishing the step changes the session underneath the page.
  const [task, setTask] = useState<'SET_UP' | 'ENTER_CODE' | null>(null)
  const [recovery, setRecovery] = useState<string[] | null>(null)
  const session = me.data
  const wanted = session?.second_step ?? (session?.signed_in && !session.user?.second_factor ? 'SET_UP' : null)
  useEffect(() => { if (!task && wanted) setTask(wanted) }, [task, wanted])

  if (me.isError) return <Navigate to="/signin" replace />
  if (session && !task && !wanted) return <Navigate to={session.signed_in ? '/' : '/signin'} replace />

  const enter = () => navigate('/', { replace: true })
  const done = (codes: string[]) => (codes.length ? setRecovery(codes) : enter())
  const title = recovery ? 'Keep these codes' : task === 'ENTER_CODE' ? 'Enter your code' : 'Add a second step'
  return (
    <main className="flex min-h-full items-center justify-center bg-canvas p-4">
      <section className="w-full max-w-[420px] rounded-[28px] bg-surface p-7 shadow-pop ring-1 ring-line sm:p-9">
        <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary"><ShieldCheck className="size-5" aria-hidden /></span>
        <h1 className="mt-5 text-2xl font-medium tracking-[-0.02em] text-ink">{title}</h1>
        {recovery ? <RecoveryCodes codes={recovery} onContinue={enter} /> : !task ? <Spinner className="mt-8" /> : (
          <>
            <p className="mt-1.5 text-sm text-muted">
              {task === 'ENTER_CODE' ? 'Open your authenticator app and type the code for PropDocs.' : 'Besides your password, a code from your phone. It keeps your account yours if the password leaks.'}
            </p>
            {task === 'SET_UP' ? <SetUp onDone={done} /> : <div className="mt-6"><CodeForm label="Code from your app" allowRecovery onDone={done} /></div>}
            <form method="post" action="/api/auth/logout" className={session?.second_step ? 'mt-6 border-t border-line pt-4' : 'hidden'}>
              <button type="submit" className="cursor-pointer text-sm text-muted hover:text-ink">Sign in as someone else</button>
            </form>
            {session?.signed_in && !session.second_step && <button type="button" onClick={enter} className="mt-6 cursor-pointer text-sm text-muted hover:text-ink">Not now</button>}
          </>
        )}
      </section>
    </main>
  )
}
