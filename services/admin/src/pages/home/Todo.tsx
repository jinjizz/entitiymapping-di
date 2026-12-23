import { ArrowRight, CircleCheck, ClipboardCheck, FileWarning, Inbox, ShieldAlert, ShieldCheck, TriangleAlert } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'

import { cx, formatMinutes, formatNumber } from '@propdocs/shared/lib/format'
import { Skeleton } from '@propdocs/shared/ui/Feedback'

import { useAccess } from '../../api/access'
import { useAccuracy } from '../../api/matching'
import type { Overview } from '../../api/overview'
import { useRuns, useSchedule } from '../../api/runs'

interface Task {
  icon: LucideIcon
  title: string
  detail: string
  action: string
  to: string
  tone: 'bad' | 'warn' | 'info'
}

const TONE = { bad: 'bg-bad-soft text-bad', warn: 'bg-warn-soft text-warn', info: 'bg-primary-soft text-primary' }
const count = (n: number, one: string, many: string) => `${formatNumber(n)} ${n === 1 ? one : many}`

/** What this person can do something about right now, most urgent first. Empty is the goal. */
function useTasks(o: Overview): Task[] {
  const { can } = useAccess()
  const docs = can('matching')
  const accuracy = useAccuracy(docs)
  const runs = useRuns('documents', 1, 1, docs)
  const schedule = useSchedule(docs)
  const last = runs.data?.items[0]
  const tasks: (Task | false)[] = [
    o.risk.published_without_approval > 0 && {
      icon: ShieldAlert, tone: 'bad', action: 'Look now', to: '/documents',
      title: `${count(o.risk.published_without_approval, 'document is', 'documents are')} public without approval`,
      detail: 'This should never happen. Take them off the website until someone has checked them.',
    },
    docs && Boolean(schedule.data?.problem) && {
      icon: TriangleAlert, tone: 'bad', action: 'See runs', to: '/jobs', title: 'Runs are not starting', detail: schedule.data?.problem ?? '',
    },
    docs && last?.state === 'failed' && {
      icon: TriangleAlert, tone: 'bad', action: 'See what to do', to: '/jobs', title: last.problem?.title ?? 'The last run failed', detail: last.problem?.fix ?? '',
    },
    docs && o.risk.waiting_for_people > 0 && {
      icon: ClipboardCheck, tone: 'warn', action: 'Review', to: '/review',
      title: `${count(o.risk.waiting_for_people, 'document needs', 'documents need')} your decision`,
      detail: `PropDocs was not sure where they belong. The oldest has waited ${formatMinutes(o.risk.oldest_wait_minutes)}.`,
    },
    can('enquiries') && o.website.enquiries_new > 0 && {
      icon: Inbox, tone: 'warn', action: 'Answer', to: '/enquiries',
      title: `${count(o.website.enquiries_new, 'enquiry', 'enquiries')} to answer`, detail: 'Someone wrote to you through the website.',
    },
    docs && (accuracy.data?.waiting ?? 0) > 0 && {
      icon: ShieldCheck, tone: 'info', action: 'Double-check', to: '/review?lane=SPOT_CHECK',
      title: `${count(accuracy.data?.waiting ?? 0, 'automatic filing', 'automatic filings')} to double-check`,
      detail: 'Picked at random. This is how you know how often PropDocs is right.',
    },
    docs && o.risk.unreadable > 0 && {
      icon: FileWarning, tone: 'info', action: 'See files', to: '/documents?status=ERROR',
      title: `${count(o.risk.unreadable, 'file', 'files')} could not be read`, detail: 'Damaged, or not really a PDF. Replace them at the source.',
    },
  ]
  return tasks.filter((t): t is Task => Boolean(t))
}

export function Todo({ overview }: { overview: Overview | undefined }) {
  return (
    <section aria-label="What needs you" className="overflow-hidden rounded-2xl bg-surface shadow-card">
      {overview ? <Tasks overview={overview} /> : <div className="space-y-3 p-5"><Skeleton className="h-12" /><Skeleton className="h-12" /></div>}
    </section>
  )
}

function Tasks({ overview }: { overview: Overview }) {
  const tasks = useTasks(overview)
  if (!tasks.length) {
    return (
      <div className="flex items-center gap-4 p-5 sm:p-6">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-ok-soft text-ok"><CircleCheck className="size-6" aria-hidden /></span>
        <div>
          <p className="text-base font-medium text-ink">You are all caught up</p>
          <p className="text-sm text-muted">PropDocs keeps checking your sources and will list anything it needs here.</p>
        </div>
      </div>
    )
  }
  return (
    <ul className="divide-y divide-line">
      {tasks.map((t) => (
        <li key={t.title}>
          <Link to={t.to} className="group flex items-center gap-3.5 px-4 py-4 hover:bg-hover sm:gap-4 sm:px-6">
            <span className={cx('flex size-10 shrink-0 items-center justify-center rounded-full', TONE[t.tone])}><t.icon className="size-5" aria-hidden /></span>
            <span className="min-w-0 flex-1">
              <span className="block text-[15px] leading-5 font-medium text-ink">{t.title}</span>
              <span className="mt-0.5 block text-sm leading-5 text-muted">{t.detail}</span>
            </span>
            <span className="hidden shrink-0 items-center gap-1 text-sm font-medium text-primary sm:flex">{t.action} <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden /></span>
            <ArrowRight className="size-4 shrink-0 text-subtle sm:hidden" aria-hidden />
          </Link>
        </li>
      ))}
    </ul>
  )
}
