import { apiFetch, postJson } from '@propdocs/shared/api/client'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export interface Tunable {
  key: string
  group: string
  label: string
  help: string
  kind: 'float' | 'int'
  minimum: number
  maximum: number
  step: number
  unit: string
  value: number
  default: number
  overridden: boolean
}

export interface RuntimeSettings {
  editable: Tunable[]
  readonly: { key: string; label: string; value: string }[]
}

export interface HoldoutPoint {
  threshold: number
  accepted: number
  precision: number
  precision_at_least?: number // 95% confidence, given how few documents were checked
  recall: number
}

export interface MatcherModel {
  version: string
  kind: string
  is_active: boolean
  trained_at: string
  trained_by: string
  label_source: string | null
  promoted: boolean
  threshold: number | null
  holdout: HoldoutPoint | null
  baseline: HoldoutPoint | null
  baseline_version: string | null
  training: Record<string, number | string>
}

export interface QualityCheck {
  key: string
  title: string
  severity: 'BLOCKING' | 'WARNING'
  passed: boolean
  detail: string
}

const KEYS = { settings: ['matching', 'settings'], models: ['matching', 'models'], quality: ['matching', 'quality'], accuracy: ['matching', 'accuracy'] }

export const useRuntimeSettings = () =>
  useQuery({ queryKey: KEYS.settings, queryFn: () => apiFetch<RuntimeSettings>('/api/admin/matching/settings') })

export function useSaveRuntimeSettings() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (values: Record<string, number | null>) =>
      apiFetch<RuntimeSettings>('/api/admin/matching/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ values }),
      }),
    onSuccess: (data) => client.setQueryData(KEYS.settings, data),
  })
}

export const useMatchers = () =>
  useQuery({
    queryKey: KEYS.models,
    queryFn: () => apiFetch<{ live: string; training: boolean; models: MatcherModel[] }>('/api/admin/matching/models'),
    refetchInterval: (query) => (query.state.data?.training ? 3000 : false),
  })

export function useTrainMatcher() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => postJson<{ job_id: number }>('/api/admin/matching/models/train', {}),
    onSuccess: () => client.invalidateQueries({ queryKey: KEYS.models }),
  })
}

export function useActivateMatcher() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (version: string) => postJson<{ live: string }>(`/api/admin/matching/models/${version}/activate`, {}),
    onSuccess: () => client.invalidateQueries({ queryKey: KEYS.models }),
  })
}

export interface MeasuredAccuracy {
  checked: number
  right: number
  accuracy: number | null
  accuracy_at_least: number | null // what the sample proves with 95% confidence
}

export const useAccuracy = (enabled = true) =>
  useQuery({
    enabled,
    queryKey: KEYS.accuracy,
    queryFn: () => apiFetch<MeasuredAccuracy & { rate: number; waiting: number; by_matcher: (MeasuredAccuracy & { version: string })[] }>(
      '/api/admin/matching/accuracy',
    ),
  })

export const useQuality = () =>
  useQuery({
    queryKey: KEYS.quality,
    queryFn: () => apiFetch<{ finished_at: string | null; checks: QualityCheck[] }>('/api/admin/matching/quality'),
  })
