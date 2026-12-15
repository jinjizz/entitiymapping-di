import { useQuery } from '@tanstack/react-query'

import { apiFetch } from '@propdocs/shared/api/client'

export interface TrendDay { day: string; auto: number; human: number }

/** The Overview's KPIs (GET /api/admin/overview): every number is a count of recorded rows, never an estimate. */
export interface Overview {
  website: { listed: number; with_public_documents: number; coverage: number | null; published_documents: number; enquiries_new: number; enquiries_week: number }
  automation: { documents: number; filed_automatically: number; rate: number; correction_rate: number | null; people_decisions: number }
  risk: { published_without_approval: number; waiting_for_people: number; oldest_wait_minutes: number; unreadable: number; unreadable_share: number | null }
  trend: TrendDay[]
}

export function useOverview() {
  return useQuery({ queryKey: ['overview'], queryFn: () => apiFetch<Overview>('/api/admin/overview'), refetchInterval: 15_000 })
}
