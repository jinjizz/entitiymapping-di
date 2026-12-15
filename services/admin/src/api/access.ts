import { apiFetch, postJson } from '@propdocs/shared/api/client'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import type { Area } from './platform'
import { useMe } from './platform'

/** What the signed-in role may see and change. Without a session (open demo mode) everything is allowed. */
export function useAccess() {
  const me = useMe()
  const permissions = me.data?.permissions
  const can = (area: Area, mode: 'read' | 'write' = 'read') => (permissions ? permissions[area][mode] : false)
  return { ready: Boolean(me.data), me: me.data, user: me.data?.user ?? null, can }
}

/** One-click sign-in as a demo role (only offered when the server has demo sign-in switched on). */
export function useDemoSignIn() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (role: string) => postJson<{ signed_in: boolean; role: string }>(`/api/auth/demo/${role.toLowerCase()}`, {}),
    onSuccess: () => client.invalidateQueries(),
  })
}

export type EnquiryStatus = 'NEW' | 'CONTACTED' | 'CLOSED'

export interface Enquiry {
  id: number
  name: string
  email: string
  phone: string | null
  company: string | null
  topic: 'LEASING' | 'TOUR' | 'DOCUMENTS' | 'GENERAL'
  property_code: string | null
  message: string
  status: EnquiryStatus
  note: string | null
  handled_by: string | null
  created_at: string
  updated_at: string
}

export interface EnquiryPage {
  items: Enquiry[]
  total: number
  page: number
  page_size: number
  counts: Record<EnquiryStatus, number>
}

export const useEnquiries = (status: EnquiryStatus | '', enabled = true, page = 1, pageSize = 25) =>
  useQuery({
    enabled,
    queryKey: ['enquiries', status, page, pageSize],
    queryFn: () =>
      apiFetch<EnquiryPage>(
        `/api/admin/enquiries?page=${page}&page_size=${pageSize}${status ? `&status=${status}` : ''}`,
      ),
    placeholderData: (previous) => previous,
  })

export function useUpdateEnquiry() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: { id: number; status?: EnquiryStatus; note?: string }) =>
      apiFetch<Enquiry>(`/api/admin/enquiries/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['enquiries'] }),
  })
}

export interface SiteLibrary {
  photos: { src: string; label: string }[]
  placeholders: { token: string; label: string }[]
}

export const useSiteLibrary = () =>
  useQuery({ queryKey: ['site-library'], queryFn: () => apiFetch<SiteLibrary>('/api/admin/site/library'), staleTime: Infinity })
