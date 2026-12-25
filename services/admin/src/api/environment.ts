import { apiFetch, postJson } from '@propdocs/shared/api/client'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import type { TestResult } from './platform'

/* The installation's configuration (Settings, Configuration). The server owns what can be changed and how it is
 * described; this only carries it. */

export type GroupKey = 'general' | 'schedule' | 'storage' | 'scans' | 'search' | 'catalogue' | 'security' | 'demo'

export interface Variable {
  key: string
  label: string
  help: string
  kind: 'text' | 'url' | 'secret' | 'switch' | 'choice' | 'languages'
  choices: { value: string; label: string }[]
  optional: boolean
  placeholder: string
  /** Always empty for a secret; `hint` says whether one is stored. */
  value: string
  hint: string
  readable: boolean
  changed_here: boolean
}

export interface Group {
  key: GroupKey
  title: string
  help: string
  testable: boolean
  variables: Variable[]
}

export interface Environment {
  groups: Group[]
  fixed: { key: string; label: string; value: string; why: string }[]
  updated_by: string | null
  updated_at: string | null
}

/** null takes the installed value back. */
export type Changes = Record<string, string | null>

const KEY = ['environment']

export const useEnvironment = () => useQuery({ queryKey: KEY, queryFn: () => apiFetch<Environment>('/api/admin/environment') })

export const useTestGroup = () =>
  useMutation({ mutationFn: ({ group, values }: { group: GroupKey; values: Changes }) => postJson<TestResult>(`/api/admin/environment/${group}/test`, { values }) })

export function useSaveGroup() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ group, values, force = false }: { group: GroupKey; values: Changes; force?: boolean }) =>
      apiFetch<Environment & { saved: boolean; test: TestResult | null }>(`/api/admin/environment/${group}`, { method: 'PUT', body: JSON.stringify({ values, force }) }),
    onSuccess: (result) => {
      client.setQueryData(KEY, result)
      if (result.saved) for (const key of ['me', 'schedule', 'system', 'events', 'auth-providers']) void client.invalidateQueries({ queryKey: [key] })
    },
  })
}
