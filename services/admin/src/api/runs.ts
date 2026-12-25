import { apiFetch, postJson, postOnce, toQuery } from '@propdocs/shared/api/client'
import type { Page } from '@propdocs/shared/api/types'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

/* Runs, written by the server in plain words (services/runs.py). The same shape whoever keeps the schedule. */

export type PipelineKey = 'documents' | 'learning'
export type StepState = 'waiting' | 'running' | 'done' | 'failed' | 'retrying'
export type StepKey = 'INGEST' | 'RESOLVE' | 'QUALITY' | 'CATALOG' | 'TRAIN'

export interface RunStep {
  key: StepKey
  label: string
  state: StepState
  started_at: string | null
  seconds: number | null
  summary: string | null
  attention: string | null
  error: string | null
  attempts: number
  progress: { done: number; total: number } | null
}

export interface Run {
  id: number
  pipeline: PipelineKey
  state: 'running' | 'succeeded' | 'failed'
  label: string
  trigger: 'SCHEDULE' | 'PERSON'
  started_by: string | null
  started_at: string
  finished_at: string | null
  seconds: number | null
  summary: string
  steps: RunStep[]
  problem: { title: string; detail: string | null; fix: string } | null
}

export interface PipelinePlan {
  key: PipelineKey
  label: string
  schedule: string | null
  next_run: string | null
  /** null when the schedule cannot be paused from here. */
  paused: boolean | null
}

export interface Schedule {
  scheduler: 'airflow' | 'engine'
  workers: number
  problem: string | null
  url: string | null
  pipelines: PipelinePlan[]
}

const LIVE_MS = 1_500
const IDLE_MS = 8_000

export function useRuns(pipeline: PipelineKey, page = 1, pageSize = 10, enabled = true, hideQuiet = false) {
  return useQuery({
    enabled,
    queryKey: ['runs', pipeline, page, pageSize, hideQuiet],
    queryFn: () => apiFetch<Page<Run>>(`/api/admin/runs${toQuery({ pipeline, page, page_size: pageSize, hide_quiet: hideQuiet || undefined })}`),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => (query.state.data?.items.some((r) => r.state === 'running') ? LIVE_MS : IDLE_MS),
  })
}

export function useSchedule(enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['schedule'],
    queryFn: () => apiFetch<Schedule>('/api/admin/runs/schedule'),
    refetchInterval: 15_000,
  })
}

export function useRunNow() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (pipeline: PipelineKey) => postOnce<{ by: 'airflow' | 'engine' }>(`/api/admin/runs/${pipeline}`, {}),
    onSettled: () => client.invalidateQueries({ queryKey: ['runs'] }),
  })
}

export function usePause() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ pipeline, paused }: { pipeline: PipelineKey; paused: boolean }) =>
      postJson<{ paused: boolean }>(`/api/admin/runs/${pipeline}/pause`, { paused }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['schedule'] }),
  })
}
