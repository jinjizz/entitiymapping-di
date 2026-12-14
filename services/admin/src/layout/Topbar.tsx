import { ChevronDown, ExternalLink, LogIn, LogOut, Play, UserRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { currentActor, setActor } from '@propdocs/shared/api/client'
import { cx } from '@propdocs/shared/lib/format'
import { Button } from '@propdocs/shared/ui/Button'
import { Input } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useStartJob, useSystem } from '../api/hooks'
import { useMe } from '../api/platform'

const WEBSITE_URL = import.meta.env.VITE_WEBSITE_URL ?? 'http://localhost:8080'

function HealthPill() {
  const { data, isError } = useSystem()
  const healthy = !isError && data && data.database.healthy && data.engine.healthy
  const degraded = healthy && !data.search.healthy
  const label = isError || !data ? 'API unreachable' : !healthy ? 'Engine offline' : degraded ? 'Search degraded' : 'All systems normal'
  const tone = !healthy ? 'bg-bad' : degraded ? 'bg-warn' : 'bg-ok'
  return (
    <Link to="/system" className="pressable flex h-8 items-center gap-2 rounded-full bg-surface px-3 text-xs font-medium text-ink-2 shadow-bevel hover:bg-[#f7f8fb]">
      <span className="relative flex size-2">
        {healthy && !degraded && <span className={cx('absolute inline-flex size-full animate-ping rounded-full opacity-60', tone)} />}
        <span className={cx('relative inline-flex size-2 rounded-full', tone)} />
      </span>
      {label}
    </Link>
  )
}

function SignedInMenu({ email, name, role }: { email: string; name: string | null; role: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="flex size-8 items-center justify-center rounded-full bg-primary text-xs font-medium text-white shadow-primary">
        {(name ?? email).slice(0, 1).toUpperCase()}
      </span>
      <span className="hidden leading-tight md:block">
        <span className="block max-w-44 truncate text-sm font-medium text-ink">{name ?? email}</span>
        <span className="block text-[11px] text-muted">{role.toLowerCase()} · SSO</span>
      </span>
      <form method="post" action="/api/auth/logout">
        <button type="submit" className="rounded-md p-1.5 text-subtle hover:bg-hover hover:text-ink" aria-label="Sign out" title="Sign out">
          <LogOut className="size-4" />
        </button>
      </form>
    </div>
  )
}

function ActorMenu() {
  const me = useMe()
  const [open, setOpen] = useState(false)
  const [actor, setDraft] = useState(currentActor())
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  if (me.data?.user) return <SignedInMenu {...me.data.user} />
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="pressable flex h-8 cursor-pointer items-center gap-2 rounded-full pr-2 pl-1 text-sm text-ink-2 hover:bg-hover"
      >
        <span className="flex size-7 items-center justify-center rounded-full bg-primary-soft text-primary">
          <UserRound className="size-4" aria-hidden />
        </span>
        <span className="hidden max-w-44 truncate md:inline">{currentActor()}</span>
        <ChevronDown className="size-4 text-subtle" aria-hidden />
      </button>
      {open && (
        <form
          className="absolute right-0 z-40 mt-2 w-72 animate-slide-in rounded-2xl bg-surface p-4 shadow-pop"
          onSubmit={(event) => {
            event.preventDefault()
            if (actor.trim()) setActor(actor.trim())
            setOpen(false)
          }}
        >
          <p className="text-sm font-medium text-ink">Demo mode identity</p>
          <p className="mt-1 text-xs text-muted">
            Recorded on every decision. With single sign-on required, the signed-in person is recorded instead.
          </p>
          <Input className="mt-3" value={actor} onChange={(e) => setDraft(e.target.value)} aria-label="Reviewer email" />
          <Button type="submit" variant="primary" size="sm" className="mt-3 w-full">
            Save
          </Button>
          <Link to="/signin" className="mt-3 flex items-center justify-center gap-1.5 text-xs font-medium text-primary hover:underline">
            <LogIn className="size-3.5" /> Sign in with SSO
          </Link>
        </form>
      )}
    </div>
  )
}

export function Topbar({ title }: { title: string }) {
  const startJob = useStartJob()
  const toast = useToast()
  return (
    <header className="sticky top-0 z-20 flex h-12 shrink-0 items-center justify-between gap-4 bg-surface/80 px-5 shadow-[inset_0_-1px_0_var(--color-line)] backdrop-blur">
      <h1 className="truncate text-sm font-medium text-ink">{title}</h1>
      <div className="flex items-center gap-2">
        <HealthPill />
        <a
          href={WEBSITE_URL}
          target="_blank"
          rel="noreferrer"
          className="pressable hidden h-8 items-center gap-1.5 rounded-full px-3 text-sm text-muted hover:bg-hover hover:text-ink lg:inline-flex"
        >
          Public site <ExternalLink className="size-3.5" aria-hidden />
        </a>
        <Button
          size="sm"
          variant="primary"
          icon={<Play className="size-3.5" />}
          loading={startJob.isPending}
          onClick={() =>
            startJob.mutate('PIPELINE', {
              onSuccess: (job) => toast.push('info', `Pipeline job #${job.id} queued`, 'Sync, extract and resolve across all sources.'),
              onError: (error) => toast.push('bad', 'Could not start pipeline', error.message),
            })
          }
        >
          Run pipeline
        </Button>
        <ActorMenu />
      </div>
    </header>
  )
}
