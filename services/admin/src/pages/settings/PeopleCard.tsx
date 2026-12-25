import { LogOut, ShieldCheck, ShieldOff } from 'lucide-react'
import { useEffect, useState } from 'react'

import { formatRelative } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button, IconButton } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { EmptyState, ErrorState, Skeleton } from '@propdocs/shared/ui/Feedback'
import { SearchInput, Select } from '@propdocs/shared/ui/Form'
import { Pagination } from '@propdocs/shared/ui/Pagination'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { PlatformUser } from '../../api/people'
import { useResetSecondFactor, useSignOutUser, useUpdateUser, useUsers } from '../../api/people'
import { providerName } from '../../components/platform/ProviderMark'
import { ROLES } from '../../help/knowledge'

function PersonRow({ user }: { user: PlatformUser }) {
  const update = useUpdateUser()
  const signOut = useSignOutUser()
  const reset = useResetSecondFactor()
  const toast = useToast()
  const who = user.name ?? user.email
  const failed = (error: Error) => toast.push('bad', 'Not changed', error.message)
  const forgetApp = () => {
    if (!window.confirm(`Reset the second step for ${who}?\n\nThey are signed out, and set up a new authenticator app the next time they sign in. Make sure it really is them asking.`)) return
    reset.mutate(user.id, { onSuccess: () => toast.push('ok', 'Second step reset', `${who} sets up a new app at the next sign-in.`), onError: failed })
  }
  return (
    <tr>
      <td className="px-6 py-3">
        <p className="font-medium text-ink">{who}</p>
        <p className="text-xs text-muted">{user.email}</p>
      </td>
      <td className="px-3 py-3"><Badge tone="info">{providerName(user.provider)}</Badge></td>
      <td className="px-3 py-3 whitespace-nowrap text-muted">
        {user.last_sign_in_at ? formatRelative(user.last_sign_in_at) : 'Never'}
        {user.sessions > 0 && <span className="block text-xs">{user.sessions === 1 ? '1 browser signed in' : `${user.sessions} browsers signed in`}</span>}
      </td>
      <td className="px-3 py-3">
        <Select value={user.role} aria-label={`Role for ${user.email}`} className="min-w-40" disabled={update.isPending}
          onChange={(e) => update.mutate({ id: user.id, body: { role: e.target.value } }, { onSuccess: () => toast.push('ok', 'Role changed', 'It applies from their next click.'), onError: failed })}>
          {ROLES.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
        </Select>
      </td>
      <td className="px-6 py-3">
        <span className="flex items-center justify-end gap-1">
          {user.second_factor && <IconButton label={`Reset the second step for ${user.email}`} onClick={forgetApp} disabled={reset.isPending}><ShieldOff className="size-4" /></IconButton>}
          {user.sessions > 0 && (
            <IconButton label={`Sign ${user.email} out everywhere`} disabled={signOut.isPending}
              onClick={() => signOut.mutate(user.id, { onSuccess: () => toast.push('ok', 'Signed out', `${who} has to sign in again.`), onError: failed })}>
              <LogOut className="size-4" />
            </IconButton>
          )}
          <Button size="sm" variant={user.active ? 'ghost' : 'secondary'} loading={update.isPending}
            onClick={() => update.mutate({ id: user.id, body: { active: !user.active } }, { onError: failed })}>
            {user.active ? 'Remove access' : 'Restore access'}
          </Button>
        </span>
      </td>
    </tr>
  )
}

/** Everyone who may use the console. A change holds from the person's next click, wherever they are signed in. */
export function PeopleCard() {
  const [typed, setTyped] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  useEffect(() => {
    const timer = window.setTimeout(() => { setQ(typed.trim()); setPage(1) }, 250)
    return () => window.clearTimeout(timer)
  }, [typed])
  const users = useUsers(q, page, pageSize)
  const nobody = users.data?.total === 0
  return (
    <Card className="overflow-hidden rounded-2xl">
      <div className="border-b border-line px-6 py-4">
        <h3 className="font-medium text-ink">People</h3>
        <p className="text-sm text-muted">Added when they first sign in, or by the company directory. What they may do is set here.</p>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-6 py-3">
        <SearchInput value={typed} onChange={setTyped} placeholder="Name or email" aria-label="Search people" className="w-full sm:w-64" />
        {users.data && !nobody && (
          <Pagination page={page} pageSize={pageSize} total={users.data.total} onPage={setPage}
            pageSizes={[10, 25, 50]} onPageSize={(size) => { setPageSize(size); setPage(1) }} />
        )}
      </div>
      {users.isError ? <ErrorState error={users.error} onRetry={() => users.refetch()} />
        : !users.data ? <Skeleton className="m-6 h-40" />
          : nobody ? <EmptyState title={q ? 'Nobody by that name' : 'Nobody has signed in yet'} description={q ? 'Try part of the name or the email address.' : 'The first person to sign in through a directory becomes an administrator.'} />
            : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[820px] text-sm">
                  <thead className="bg-canvas text-left text-xs text-muted">
                    <tr>
                      <th className="px-6 py-2.5 font-medium">Person</th>
                      <th className="px-3 py-2.5 font-medium">Comes from</th>
                      <th className="px-3 py-2.5 font-medium">Last sign-in</th>
                      <th className="px-3 py-2.5 font-medium">Role</th>
                      <th className="px-6 py-2.5 text-right font-medium">Access</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">{users.data.items.map((user) => <PersonRow key={user.id} user={user} />)}</tbody>
                </table>
              </div>
            )}
      <p className="flex items-center gap-2 border-t border-line px-6 py-3 text-[13px] text-muted">
        <ShieldCheck className="size-4 shrink-0" aria-hidden /> <span>The shield resets a lost authenticator app. Who needs a second step is set under Configuration.</span>
      </p>
    </Card>
  )
}
