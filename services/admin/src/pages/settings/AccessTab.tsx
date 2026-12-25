import { Lock, LockOpen, LogIn } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useIdentity, useMe, useSetAccess } from '../../api/platform'
import { CopyField } from '../../components/platform/ConfigForm'
import { apiUrl } from '../../lib/links'
import { PeopleCard } from './PeopleCard'
import { TokensCard } from './TokensCard'

/** Lets the company directory add people and take them away by itself (SCIM 2.0), instead of waiting for a sign-in. */
function DirectorySync() {
  const [fresh, setFresh] = useState<string>()
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card className="h-fit rounded-2xl p-6">
        <h3 className="font-medium text-ink">Keep people in step with your directory</h3>
        <p className="mt-1 text-sm text-muted">
          When someone leaves, Microsoft Entra, Okta or another directory tells PropDocs, and their access ends at once. New
          people start on the website team; an administrator gives them another role here.
        </p>
        <div className="mt-4"><CopyField label="Address for the directory (SCIM 2.0)" value={`${apiUrl()}/scim/v2`} /></div>
        <p className="mt-4 text-[13px] leading-5 text-muted">
          In the directory, switch on provisioning for the PropDocs application, paste this address and a token from here,
          and let it test the connection.
        </p>
      </Card>
      <TokensCard scope="SCIM" title="Tokens for the directory" hint="Can add and remove people, and nothing else. Shown once."
        placeholder="For example Entra provisioning" fresh={fresh} onFresh={setFresh} />
    </div>
  )
}

export function AccessTab() {
  const identity = useIdentity()
  const me = useMe()
  const setAccess = useSetAccess()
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
                  ? 'On. Everyone signs in before they see the console, and decisions are recorded under the signed-in person. The public website is unaffected.'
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

      <PeopleCard />
      <DirectorySync />
    </div>
  )
}
