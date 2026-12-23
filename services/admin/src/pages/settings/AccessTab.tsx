import { Lock, LockOpen, LogIn } from 'lucide-react'

import { formatRelative } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { EmptyState } from '@propdocs/shared/ui/Feedback'
import { Select } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useIdentity, useMe, useSetAccess, useUpdateUser, useUsers } from '../../api/platform'
import { ROLES as KNOWN_ROLES } from '../../help/knowledge'

const ROLES = KNOWN_ROLES.map((r) => ({ value: r.id, label: r.label }))

export function AccessTab() {
  const identity = useIdentity()
  const me = useMe()
  const users = useUsers()
  const setAccess = useSetAccess()
  const updateUser = useUpdateUser()
  const toast = useToast()
  const required = identity.data?.require_sign_in ?? false
  const anyProvider = identity.data?.providers.some((p) => p.enabled) ?? false

  return (
    <div className="space-y-6">
      <Card className="rounded-2xl p-6">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="flex gap-4">
            <span className={`flex size-11 items-center justify-center rounded-xl ${required ? 'bg-ok-soft text-ok' : 'bg-warn-soft text-warn'}`}>
              {required ? <Lock className="size-5" /> : <LockOpen className="size-5" />}
            </span>
            <div>
              <h3 className="font-medium text-ink">Require sign-in for the console</h3>
              <p className="mt-1 max-w-2xl text-sm text-muted">
                {required
                  ? 'On. Every console request needs a directory session, and decisions are recorded under the signed-in person. The public website is unaffected.'
                  : 'Off (demo mode). The reviewer name in the top bar is recorded on decisions. Turn this on once a directory is connected.'}
              </p>
              {!required && !me.data?.signed_in && anyProvider && (
                <a href="/signin" className="mt-2 inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline">
                  <LogIn className="size-4" /> Sign in first to prove it works
                </a>
              )}
            </div>
          </div>
          <Button
            variant={required ? 'danger' : 'primary'}
            loading={setAccess.isPending}
            disabled={!required && !anyProvider}
            onClick={() =>
              setAccess.mutate(!required, {
                onSuccess: () => toast.push('ok', required ? 'Sign-in no longer required' : 'Sign-in is now required'),
                onError: (error) => toast.push('bad', 'Not changed', error.message),
              })
            }
          >
            {required ? 'Turn off' : 'Require sign-in'}
          </Button>
        </div>
      </Card>

      <Card className="overflow-hidden rounded-2xl">
        <div className="border-b border-line px-6 py-4">
          <h3 className="font-medium text-ink">People</h3>
          <p className="text-sm text-muted">Created on first sign-in. The directory stays the authority; roles are set here.</p>
        </div>
        {users.data && users.data.length === 0 ? (
          <EmptyState title="Nobody has signed in yet" description="The first person to sign in through a directory becomes an administrator." />
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-canvas text-left text-xs text-muted">
              <tr>
                <th className="px-6 py-2.5 font-medium">Person</th>
                <th className="px-3 py-2.5 font-medium">Directory</th>
                <th className="px-3 py-2.5 font-medium">Last sign-in</th>
                <th className="px-3 py-2.5 font-medium">Role</th>
                <th className="px-6 py-2.5 text-right font-medium">Access</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {users.data?.map((user) => (
                <tr key={user.id}>
                  <td className="px-6 py-3">
                    <p className="font-medium text-ink">{user.name ?? user.email}</p>
                    <p className="text-xs text-muted">{user.email}</p>
                  </td>
                  <td className="px-3 py-3"><Badge tone="info">{{ ENTRA: 'Microsoft', GOOGLE: 'Google' }[user.provider as string] ?? 'Demo'}</Badge></td>
                  <td className="px-3 py-3 text-muted">{formatRelative(user.last_sign_in_at)}</td>
                  <td className="px-3 py-3">
                    <Select
                      value={user.role}
                      onChange={(e) => updateUser.mutate({ id: user.id, body: { role: e.target.value } })}
                      aria-label={`Role for ${user.email}`}
                    >
                      {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
                    </Select>
                  </td>
                  <td className="px-6 py-3 text-right">
                    <Button size="sm" variant={user.active ? 'ghost' : 'secondary'} onClick={() => updateUser.mutate({ id: user.id, body: { active: !user.active } })}>
                      {user.active ? 'Remove access' : 'Restore access'}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
