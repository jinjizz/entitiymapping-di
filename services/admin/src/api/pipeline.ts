import { apiFetch, postJson, toQuery } from '@propdocs/shared/api/client'
import type { Page } from '@propdocs/shared/api/types'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export interface Pipeline {
  dag_id: string
  label: string
  paused: boolean | null
  schedule: string | null
  next_run: string | null
}

export interface PipelineRun {
  run_id: string
  state: string | null
  run_type: string | null
  started_at: string | null
  ended_at: string | null
  duration: number | null
}

export interface PipelineStep {
  step: string
  label: string
  state: string | null
  duration: number | null
  tries: number | null
}

/** Airflow's pipelines; ``retry: false`` because "not the scheduler here" is an answer, not a glitch. */
export function usePipelines() {
  return useQuery({ queryKey: ['pipelines'], queryFn: () => apiFetch<{ items: Pipeline[] }>('/api/admin/pipeline'), retry: false })
}

export function usePipelineRuns(dagId: string, page: number, pageSize: number) {
  return useQuery({
    queryKey: ['pipeline-runs', dagId, page, pageSize],
    queryFn: () => apiFetch<Page<PipelineRun>>(`/api/admin/pipeline/${dagId}/runs${toQuery({ page, page_size: pageSize })}`),
    placeholderData: keepPreviousData,
    refetchInterval: 15_000,
    retry: false,
  })
}

export function usePipelineSteps(dagId: string, runId: string | null) {
  return useQuery({
    queryKey: ['pipeline-steps', dagId, runId],
    queryFn: () => apiFetch<PipelineStep[]>(`/api/admin/pipeline/${dagId}/runs/${encodeURIComponent(runId ?? '')}/steps`),
    enabled: runId !== null,
  })
}

export function usePausePipeline() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ dagId, paused }: { dagId: string; paused: boolean }) => postJson(`/api/admin/pipeline/${dagId}/pause`, { paused }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['pipelines'] }),
  })
}

export function useRunPipeline() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (dagId: string) => postJson<{ run_id: string }>(`/api/admin/pipeline/${dagId}/run`, {}),
    onSuccess: () => client.invalidateQueries({ queryKey: ['pipeline-runs'] }),
  })
}
