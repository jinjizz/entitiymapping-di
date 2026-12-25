import { KeyRound } from 'lucide-react'

/* How each way in is named and drawn, on the sign-in page, in Settings and in System health. Marks and names are used
 * only to say which directory it is; credits are in /integrations/CREDITS.txt. */

const MARK: Record<string, string> = { ENTRA: '/integrations/microsoft.svg', GOOGLE: '/integrations/google.svg' }
const SHORT: Record<string, string> = {
  ENTRA: 'Microsoft', GOOGLE: 'Google', OIDC: 'Single sign-on', SAML: 'SAML', SCIM: 'Directory sync', SETUP: 'Setup link', DEMO: 'Demo',
}

export const providerName = (id: string) => SHORT[id] ?? id

export function ProviderMark({ id, className = 'size-5' }: { id: string; className?: string }) {
  return MARK[id] ? <img src={MARK[id]} alt="" className={className} /> : <KeyRound className={`${className} text-ink-2`} aria-hidden />
}
