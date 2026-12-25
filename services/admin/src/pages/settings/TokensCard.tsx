import { KeyRound, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'

import { cx, formatDateTime, formatRelative } from '@propdocs/shared/lib/format'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { Input, Select } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { ApiTokenRow, TokenScope } from '../../api/people'
import { useCreateToken, useRevokeToken, useTokens } from '../../api/people'
import { CopyField } from '../../components/platform/ConfigForm'

const LIFETIMES = [[30, '30 days'], [90, '90 days'], [180, '180 days'], [365, 'One year']] as const
const SOON_MS = 14 * 86_400_000

/** When it stops, and whether someone has to act before that. */
function Ends({ token }: { token: ApiTokenRow }) {
  if (!token.expires_at) return <span className="text-warn">never ends; replace it</span>
  const left = new Date(token.expires_at).getTime() - Date.now()
  return <span className={cx(left <= 0 ? 'text-bad' : left < SOON_MS && 'text-warn')} title={formatDateTime(token.expires_at)}>
    {left <= 0 ? 'ended; make a new one' : `ends in ${Math.ceil(left / 86_400_000)} days`}
  </span>
}

/** Tokens for one purpose. A token made for an AI tool cannot manage people, and the other way round. */
export function TokensCard({ scope, title, hint, placeholder, fresh, onFresh }: {
  scope: TokenScope; title: string; hint: string; placeholder: string; fresh?: string; onFresh: (token: string) => void
}) {
  const tokens = useTokens()
  const create = useCreateToken()
  const revoke = useRevokeToken()
  const toast = useToast()
  const [label, setLabel] = useState('')
  const [days, setDays] = useState(90)
  const rows = tokens.data?.filter((t) => t.scope === scope)
  return (
    <Card className="h-fit rounded-2xl">
      <div className="border-b border-line px-6 py-4">
        <h3 className="font-medium text-ink">{title}</h3>
        <p className="text-sm text-muted">{hint}</p>
      </div>
      <form className="flex flex-wrap gap-2 px-6 py-4" onSubmit={(event) => {
        event.preventDefault()
        if (!label.trim()) return
        create.mutate({ label: label.trim(), scope, days }, {
          onSuccess: (result) => { onFresh(result.token); setLabel(''); toast.push('ok', 'Token created', 'Copy it now: it will not be shown again.') },
          onError: (error) => toast.push('bad', 'Token not created', error.message),
        })
      }}>
        <Input className="min-w-40 flex-1" value={label} maxLength={80} onChange={(e) => setLabel(e.target.value)} placeholder={placeholder} aria-label="What it is for" />
        <Select className="!w-32" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="How long it works">
          {LIFETIMES.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
        </Select>
        <Button type="submit" variant="primary" icon={<Plus className="size-4" />} loading={create.isPending}>Create</Button>
      </form>
      {fresh && <div className="mx-6 mb-4 rounded-xl bg-ok-soft p-3 ring-1 ring-ok/20"><CopyField label="New token (copy now)" value={fresh} /></div>}
      <ul className="divide-y divide-line border-t border-line">
        {rows?.length === 0 && <li className="px-6 py-6 text-sm text-muted">No tokens yet.</li>}
        {rows?.map((t) => (
          <li key={t.id} className="flex items-center gap-3 px-6 py-3">
            <KeyRound className="size-4 shrink-0 text-subtle" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-ink">{t.label}</p>
              <p className="text-xs leading-5 text-muted">
                <span className="font-mono">{t.prefix}…</span> · by {t.created_by} · {t.last_used_at ? `used ${formatRelative(t.last_used_at)}` : 'never used'} · <Ends token={t} />
              </p>
            </div>
            <Button size="xs" variant="ghost" aria-label={`Cancel ${t.label}`} onClick={() => revoke.mutate(t.id)}><Trash2 className="size-4" /></Button>
          </li>
        ))}
      </ul>
    </Card>
  )
}
