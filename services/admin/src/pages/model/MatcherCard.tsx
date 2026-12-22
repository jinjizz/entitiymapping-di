import { RotateCcw, Sparkles } from 'lucide-react'

import { formatDateTime, formatPercent } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card, CardBody, CardHeader } from '@propdocs/shared/ui/Card'
import { Skeleton } from '@propdocs/shared/ui/Feedback'
import { useToast } from '@propdocs/shared/ui/Toast'

import { type MatcherModel, useActivateMatcher, useMatchers, useTrainMatcher } from '../../api/matching'

const RULES = 'rules-v2'

/** One sentence an operations lead can repeat: how much it automates, and how often it was right. */
function verdict(model: MatcherModel): string {
  if (!model.holdout) return 'Not enough reviewed documents yet to judge this matcher.'
  const auto = formatPercent(model.holdout.recall)
  const right = formatPercent(model.holdout.precision, 1)
  const base = model.baseline ? ` The matcher before it managed ${formatPercent(model.baseline.recall)}.` : ''
  const floor = model.holdout.precision_at_least
  const proven = floor ? ` With ${model.holdout.accepted} documents checked, that proves at least ${formatPercent(floor, 1)}.` : ''
  return `On documents it had never seen, it matched ${auto} without a person and was right ${right} of the time.${proven}${base}`
}

export function MatcherCard() {
  const matchers = useMatchers()
  const train = useTrainMatcher()
  const activate = useActivateMatcher()
  const toast = useToast()
  const data = matchers.data
  const live = data?.models.find((m) => m.is_active)
  const latest = data?.models[0]

  const switchTo = (version: string, label: string) =>
    activate.mutate(version, {
      onSuccess: () => toast.push('ok', label, 'Documents waiting for review are being re-checked.'),
      onError: (error) => toast.push('bad', 'Could not switch matcher', error.message),
    })

  return (
    <Card>
      <CardHeader
        title="Matcher in use"
        description="The matcher learns from every approval and correction. A new version goes live only if it beats the current one on documents it has never seen."
        actions={
          <Button
            size="sm"
            icon={<Sparkles className="size-3.5" />}
            disabled={train.isPending || data?.training}
            onClick={() => train.mutate(undefined, { onSuccess: () => toast.push('info', 'Retraining started', 'The result appears here when it finishes.') })}
          >
            {data?.training ? 'Retraining…' : 'Retrain now'}
          </Button>
        }
      />
      <CardBody className="space-y-4">
        {!data ? (
          <Skeleton className="h-24" />
        ) : live ? (
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="ok" dot>Learned matcher</Badge>
              <span className="text-xs text-muted">since {formatDateTime(live.trained_at)} · {live.version}</span>
            </div>
            <p className="mt-2 text-sm text-ink-2">{verdict(live)}</p>
            <Button size="xs" variant="secondary" className="mt-3" icon={<RotateCcw className="size-3.5" />} disabled={activate.isPending} onClick={() => switchTo(RULES, 'Switched back to the rule matcher')}>
              Switch back to the rule matcher
            </Button>
          </div>
        ) : (
          <div>
            <Badge tone="neutral" dot>Rule matcher</Badge>
            <p className="mt-2 text-sm text-ink-2">
              Fixed rules: property codes, parcel numbers, learned aliases, address and postcode. Retrain to let the
              matcher learn how much each clue is worth from your reviewers' decisions.
            </p>
          </div>
        )}
        {latest && !latest.is_active && (
          <div className="rounded-lg bg-canvas p-3 text-sm shadow-card">
            <p className="font-medium text-ink">Latest training {latest.promoted ? 'went live' : 'did not go live'}</p>
            <p className="mt-1 text-ink-2">
              {verdict(latest)}
              {!latest.promoted && ' It was not better than the matcher in use, so nothing changed.'}
            </p>
            {!latest.promoted && latest.holdout && (
              <Button size="xs" variant="secondary" className="mt-2" disabled={activate.isPending} onClick={() => switchTo(latest.version, 'Matcher switched')}>
                Use it anyway
              </Button>
            )}
          </div>
        )}
      </CardBody>
    </Card>
  )
}
