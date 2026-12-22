import { apiFetch, postJson, toQuery } from '@propdocs/shared/api/client'
import type {
  AuditEntry, DocStatus, DocumentDetail, DocumentRow, Evaluation, Job, Metrics, Page, PolicySettings,
  Property, PropertyFilters, PropertyPage, SourceInfo, SystemStatus,
} from '@propdocs/shared/api/types'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export type JobKind = 'INGEST' | 'RESOLVE' | 'PIPELINE'
export type BulkAction = 'APPROVE' | 'DISCARD'

export interface DocumentFilters {
  status: DocStatus[]
  doc_type: string[]
  source_id?: number
  q: string
  min_score?: number
  max_score?: number
  spot_check?: boolean
  page: number
  page_size: number
}

export interface BulkResult {
  done: number[]
  failed: { document_id: number; error: string }[]
}

const LIVE_MS = 5_000

export function useMetrics(enabled = true) {
  return useQuery({ queryKey: ['metrics'], queryFn: () => apiFetch<Metrics>('/api/admin/metrics'), refetchInterval: LIVE_MS, enabled })
}

export function useSystem(enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['system'],
    queryFn: () => apiFetch<SystemStatus>('/api/admin/system'),
    refetchInterval: 10_000,
    retry: false,
  })
}

export function useDocuments(filters: DocumentFilters) {
  return useQuery({
    queryKey: ['documents', filters],
    queryFn: () => apiFetch<Page<DocumentRow>>(`/api/admin/documents${toQuery({ ...filters })}`),
    placeholderData: keepPreviousData,
  })
}

export function useDocument(id: number | null) {
  return useQuery({
    queryKey: ['document', id],
    queryFn: () => apiFetch<DocumentDetail>(`/api/admin/documents/${id}`),
    enabled: id !== null,
  })
}

export const adminFileUrl = (id: number): string => `/api/admin/documents/${id}/file`

export function useSettings() {
  return useQuery({ queryKey: ['settings'], queryFn: () => apiFetch<PolicySettings>('/api/admin/settings'), staleTime: 300_000 })
}

export function useEvaluation() {
  return useQuery({ queryKey: ['evaluation'], queryFn: () => apiFetch<Evaluation>('/api/admin/evaluation') })
}

export function useAudit(page: number, filters: { method?: string; actor?: string; document_id?: number }, enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['audit', page, filters],
    queryFn: () => apiFetch<Page<AuditEntry>>(`/api/admin/audit${toQuery({ page, page_size: 50, ...filters })}`),
    placeholderData: keepPreviousData,
  })
}

export function useJobs(page = 1, pageSize = 20) {
  return useQuery({
    queryKey: ['jobs', page, pageSize],
    queryFn: () => apiFetch<Page<Job>>(`/api/admin/jobs${toQuery({ page, page_size: pageSize })}`),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.items.some((j) => j.status === 'RUNNING' || j.status === 'QUEUED') ? 1_000 : LIVE_MS,
  })
}

export function useSources() {
  return useQuery({ queryKey: ['sources'], queryFn: () => apiFetch<SourceInfo[]>('/api/admin/sources'), refetchInterval: 15_000 })
}

/** Buildings page by page, with the filters and the facet counts for the chips. */
export function useCoverage(page: number, pageSize: number, filters: PropertyFilters) {
  return useQuery({
    queryKey: ['coverage', page, pageSize, filters],
    queryFn: () =>
      apiFetch<PropertyPage>(
        `/api/admin/properties/coverage${toQuery({
          page, page_size: pageSize, q: filters.q || undefined, state: filters.state, city: filters.city || undefined,
          doc_type: filters.doc_type || undefined, missing_type: filters.missing_type || undefined, sort: filters.sort,
        })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function usePropertySearch(q: string) {
  return useQuery({
    queryKey: ['property-search', q],
    queryFn: () => apiFetch<Property[]>(`/api/admin/properties/search${toQuery({ q, limit: 12 })}`),
    enabled: q.trim().length >= 2,
  })
}

function useInvalidateAll() {
  const client = useQueryClient()
  return () => client.invalidateQueries()
}

export function useAssign() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, propertyId }: { id: number; propertyId?: number }) =>
      postJson<DocumentDetail>(`/api/admin/documents/${id}/assign`, { property_id: propertyId ?? null }),
    onSuccess: invalidate,
  })
}

/** File a document under one more property, or take it off one of several. */
export function useCoverProperty() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, propertyId, remove = false }: { id: number; propertyId: number; remove?: boolean }) =>
      apiFetch<DocumentDetail>(`/api/admin/documents/${id}/properties/${propertyId}`, { method: remove ? 'DELETE' : 'POST' }),
    onSuccess: invalidate,
  })
}

export function useDiscard() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, reason }: { id: number; reason?: string }) =>
      postJson<DocumentDetail>(`/api/admin/documents/${id}/discard`, { reason }),
    onSuccess: invalidate,
  })
}

export function useBulk() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ ids, action }: { ids: number[]; action: BulkAction }) =>
      postJson<BulkResult>('/api/admin/documents/bulk', { document_ids: ids, action }),
    onSuccess: invalidate,
  })
}

export function useStartJob() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (kind: JobKind) => postJson<Job>(`/api/admin/jobs/${kind}`, {}),
    onSuccess: invalidate,
  })
}
