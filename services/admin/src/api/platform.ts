import { apiFetch, postJson } from '@propdocs/shared/api/client'

import type { Links } from '../lib/links'
import { rememberLinks } from '../lib/links'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export interface Check {
  id: string
  status: 'OK' | 'WARN' | 'FAIL'
  message: string
}

export interface TestResult {
  ok: boolean
  checks: Check[]
  at?: string
  sample?: { rel_path: string; size_bytes: number; verified: boolean }[]
}

export interface FieldDef {
  key: string
  label: string
  help: string
  placeholder: string
  secret: boolean
  optional: boolean
  multiline?: boolean
  widget?: string
}

export interface ToolMapping {
  list_tool: string
  list_args: Record<string, string>
  files_key: string
  fetch_tool: string
  fetch_args: Record<string, string>
  content_key: string
  fields: { rel_path: string; size_bytes: string; modified_at: string; sha256: string }
}

export interface DiscoveredTool {
  name: string
  description: string
  arguments: string[]
  read_only: boolean
}

export interface Discovery {
  tools: DiscoveredTool[]
  speaks_contract: boolean
  suggested_mapping: ToolMapping | null
}

export interface SessionUser {
  email: string
  name: string | null
  role: string
  role_label: string
  provider: string
}

export type Area = 'documents' | 'matching' | 'operations' | 'connections' | 'website' | 'enquiries' | 'platform'

export interface Me {
  organisation: string
  links: Links
  signed_in: boolean
  sign_in_required: boolean
  user: SessionUser | null
  permissions: Record<Area, { read: boolean; write: boolean }>
}

export interface ProviderView {
  id: 'ENTRA' | 'GOOGLE'
  name: string
  docs_url: string
  enabled: boolean
  redirect_uri: string
  setup_steps: string[]
  fields: FieldDef[]
  config: Record<string, string>
  secret_hint: string
  secret_readable: boolean
  last_test: TestResult | null
  updated_by: string | null
  updated_at: string | null
}

export interface IdentityView {
  providers: ProviderView[]
  require_sign_in: boolean
  dev_secret_key: boolean
}

export interface PlatformUser {
  id: number
  email: string
  name: string | null
  provider: string
  role: string
  active: boolean
  last_sign_in_at: string | null
}

export interface ApiTokenRow {
  id: number
  label: string
  prefix: string
  created_by: string
  created_at: string
  last_used_at: string | null
}

export interface PlatformEvent {
  id: number
  action: string
  actor: string
  target: string | null
  detail: string | null
  created_at: string
}

export interface CatalogEntry {
  kind: string
  name: string
  vendor: string
  summary: string
  permissions: string
  fields: FieldDef[]
}

export interface ConnectionRow {
  id: number | null
  name: string
  kind: string
  kind_name: string
  enabled: boolean
  config: Record<string, string>
  secret_hint: string
  last_test: TestResult | null
  documents: number
  created_by: string
  created_at: string | null
  managed: boolean
}

export interface ConnectorCallRow {
  id: number
  tool: string
  source: string | null
  outcome: string
  detail: string | null
  duration_ms: number
  created_at: string
}

export interface SiteField {
  key: string
  label: string
  kind: 'text' | 'textarea' | 'rich' | 'email' | 'phone' | 'url' | 'image' | 'list'
  max: number
  optional?: boolean
  help?: string
  min?: number
  max_items?: number
  item_fields?: SiteField[]
}

export interface SitePage {
  id: string
  label: string
  path: string
  sections: { id: string; label: string; fields: SiteField[] }[]
  draft: Record<string, Record<string, unknown>>
  published: Record<string, Record<string, unknown>>
  has_unpublished: boolean
  version: number
  updated_by: string | null
  updated_at: string | null
  published_at: string | null
}

export interface Revision {
  id: number
  version: number
  actor: string
  created_at: string
}

const put = <T>(path: string, body: unknown) => apiFetch<T>(path, { method: 'PUT', body: JSON.stringify(body) })
const patch = <T>(path: string, body: unknown) => apiFetch<T>(path, { method: 'PATCH', body: JSON.stringify(body) })

export const useMe = () => useQuery({ queryKey: ['me'], queryFn: () => apiFetch<Me>('/api/auth/me').then(rememberLinks), staleTime: 30_000 })

export interface DemoRole {
  role: string
  name: string
  email: string
  label: string
  summary: string
}

export interface AuthProviders {
  organisation: string
  links: Links
  providers: { id: string; name: string }[]
  sign_in_required: boolean
  demo_roles: DemoRole[]
}

export const useAuthProviders = () =>
  useQuery({
    queryKey: ['auth-providers'],
    queryFn: () => apiFetch<AuthProviders>('/api/auth/providers').then(rememberLinks),
  })

export const useIdentity = () =>
  useQuery({ queryKey: ['identity'], queryFn: () => apiFetch<IdentityView>('/api/admin/platform/identity') })

export interface ProviderInput {
  enabled: boolean
  config: Record<string, string>
  secret: string | null
}

function useInvalidate(...keys: string[]) {
  const client = useQueryClient()
  return () => keys.forEach((key) => client.invalidateQueries({ queryKey: [key] }))
}

export function useSaveProvider() {
  const done = useInvalidate('identity', 'events', 'auth-providers')
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: ProviderInput }) => put<ProviderView>(`/api/admin/platform/identity/${id}`, body),
    onSuccess: done,
  })
}

export function useTestProvider() {
  const done = useInvalidate('identity', 'events')
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: ProviderInput }) => postJson<TestResult>(`/api/admin/platform/identity/${id}/test`, body),
    onSuccess: done,
  })
}

export function useSetAccess() {
  const done = useInvalidate('identity', 'events', 'me')
  return useMutation({
    mutationFn: (requireSignIn: boolean) => put('/api/admin/platform/access', { require_sign_in: requireSignIn }),
    onSuccess: done,
  })
}

export const useUsers = () => useQuery({ queryKey: ['users'], queryFn: () => apiFetch<PlatformUser[]>('/api/admin/platform/users') })

export function useUpdateUser() {
  const done = useInvalidate('users', 'events')
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: { role?: string; active?: boolean } }) => patch(`/api/admin/platform/users/${id}`, body),
    onSuccess: done,
  })
}

export const useTokens = () => useQuery({ queryKey: ['tokens'], queryFn: () => apiFetch<ApiTokenRow[]>('/api/admin/platform/tokens') })

export function useCreateToken() {
  const done = useInvalidate('tokens', 'events')
  return useMutation({
    mutationFn: (label: string) => postJson<{ id: number; label: string; token: string }>('/api/admin/platform/tokens', { label }),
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

export interface Paged<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export const useEvents = (page = 1, pageSize = 25) =>
  useQuery({
    queryKey: ['events', page, pageSize],
    queryFn: () => apiFetch<Paged<PlatformEvent>>(`/api/admin/platform/events?page=${page}&page_size=${pageSize}`),
    placeholderData: (previous) => previous,
  })

export const useCatalog = () =>
  useQuery({ queryKey: ['catalog'], queryFn: () => apiFetch<CatalogEntry[]>('/api/admin/connections/catalog'), staleTime: Infinity })

export const useConnections = () =>
  useQuery({ queryKey: ['connections'], queryFn: () => apiFetch<ConnectionRow[]>('/api/admin/connections'), refetchInterval: 10_000 })

export const useConnectorCalls = (page = 1, pageSize = 25) =>
  useQuery({
    queryKey: ['connector-calls', page, pageSize],
    queryFn: () => apiFetch<Paged<ConnectorCallRow>>(`/api/admin/connections/calls?page=${page}&page_size=${pageSize}`),
    placeholderData: (previous) => previous,
    refetchInterval: page === 1 ? 5_000 : false,
  })

export function useCreateConnection() {
  const done = useInvalidate('connections', 'events')
  return useMutation({
    mutationFn: (body: { name: string; kind: string; config: Record<string, string>; secret: string | null }) =>
      postJson<ConnectionRow>('/api/admin/connections', body),
    onSuccess: done,
  })
}

export function useUpdateConnection() {
  const done = useInvalidate('connections', 'events')
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: { config?: Record<string, string>; secret?: string | null; enabled?: boolean } }) =>
      put<ConnectionRow>(`/api/admin/connections/${id}`, body),
    onSuccess: done,
  })
}

export function useTestConnection() {
  const done = useInvalidate('connections', 'events', 'connector-calls')
  return useMutation({ mutationFn: (id: number) => postJson<TestResult>(`/api/admin/connections/${id}/test`, {}), onSuccess: done })
}

export const useDiscoverServer = () =>
  useMutation({ mutationFn: (body: { url: string; token: string }) => postJson<Discovery>('/api/admin/connections/discover', body) })

export const useSitePages = () => useQuery({ queryKey: ['site-pages'], queryFn: () => apiFetch<SitePage[]>('/api/admin/site') })

export const useRevisions = (pageId: string) =>
  useQuery({ queryKey: ['revisions', pageId], queryFn: () => apiFetch<Revision[]>(`/api/admin/site/${pageId}/revisions`) })

export function useSiteAction() {
  const done = useInvalidate('site-pages', 'revisions', 'events')
  return useMutation({
    mutationFn: ({ pageId, action, content, revisionId }: {
      pageId: string
      action: 'draft' | 'publish' | 'discard' | 'restore'
      content?: unknown
      revisionId?: number
    }) => {
      if (action === 'draft') return put(`/api/admin/site/${pageId}/draft`, content)
      if (action === 'restore') return postJson(`/api/admin/site/${pageId}/revisions/${revisionId}/restore`, {})
      return postJson(`/api/admin/site/${pageId}/${action}`, {})
    },
    onSuccess: done,
  })
}
