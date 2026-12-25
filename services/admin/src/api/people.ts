import { apiFetch, postJson, toQuery } from '@propdocs/shared/api/client'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import type { Paged } from './platform'
import { useInvalidate } from './platform'

/* People and machines: who may use the console, their open sessions, the second step, and access tokens. */

export interface PlatformUser {
  id: number
  email: string
  name: string | null
  provider: string
  role: string
  active: boolean
  last_sign_in_at: string | null
  /** Browsers signed in as this person right now. */
  sessions: number
  second_factor: boolean
}

export type TokenScope = 'MCP' | 'SCIM'

export interface ApiTokenRow {
  id: number
  label: string
  prefix: string
  scope: TokenScope
  created_by: string
  created_at: string
  last_used_at: string | null
  /** null only for a token made before tokens had an end. */
  expires_at: string | null
}

export const useUsers = (q: string, page: number, pageSize: number) =>
  useQuery({
    queryKey: ['users', q, page, pageSize],
    queryFn: () => apiFetch<Paged<PlatformUser>>(`/api/admin/platform/users${toQuery({ q, page, page_size: pageSize })}`),
    placeholderData: (previous) => previous,
  })

export function useUpdateUser() {
  const done = useInvalidate('users', 'events')
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: { role?: string; active?: boolean } }) =>
      apiFetch(`/api/admin/platform/users/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
    onSuccess: done,
  })
}

export function useSignOutUser() {
  const done = useInvalidate('users', 'events', 'me')
  return useMutation({
    mutationFn: (id: number) => postJson<{ ended: number }>(`/api/admin/platform/users/${id}/sign-out`, {}),
    onSuccess: done,
  })
}

/** For a lost phone. They are signed out and set up a new app next time. */
export function useResetSecondFactor() {
  const done = useInvalidate('users', 'events', 'me')
  return useMutation({
    mutationFn: (id: number) => apiFetch(`/api/admin/platform/users/${id}/second-factor`, { method: 'DELETE' }),
    onSuccess: done,
  })
}

export const useTokens = () => useQuery({ queryKey: ['tokens'], queryFn: () => apiFetch<ApiTokenRow[]>('/api/admin/platform/tokens') })

export function useCreateToken() {
  const done = useInvalidate('tokens', 'events')
  return useMutation({
    mutationFn: (body: { label: string; scope: TokenScope; days: number }) =>
      postJson<{ id: number; label: string; token: string }>('/api/admin/platform/tokens', body),
    onSuccess: done,
  })
}

export function useRevokeToken() {
  const done = useInvalidate('tokens', 'events')
  return useMutation({
    mutationFn: (id: number) => apiFetch(`/api/admin/platform/tokens/${id}`, { method: 'DELETE' }),
    onSuccess: done,
  })
}

/** A new secret for an authenticator app, as an image and as text. Asking again replaces it. */
export const useBeginSecondStep = () =>
  useMutation({ mutationFn: () => postJson<{ secret: string; qr: string }>('/api/auth/second-step/begin', {}) })

export function useSecondStep() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (code: string) => postJson<{ signed_in: boolean; recovery_codes: string[] | null }>('/api/auth/second-step', { code }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['me'] }),
  })
}
