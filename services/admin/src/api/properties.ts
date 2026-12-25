import { apiFetch, postOnce } from '@propdocs/shared/api/client'
import type { Property } from '@propdocs/shared/api/types'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

/** What a person fills in for a property. Location is left to the server (the ZIP code's centre) when blank. */
export interface PropertyForm {
  street_number: string
  street_name: string
  city: string
  state?: string | null
  zipcode: string
  building_sqft: number
  lot_sqft: number
  year_built: number
  condition: number
  grade: number
  is_listed: boolean
}

export interface AttachedDocument {
  id: number
  file_name: string
  doc_type: string
  status: string
  source_name: string
  is_published: boolean
  human_verified: boolean
}

export function useProperty(id: number | null) {
  return useQuery({
    queryKey: ['property', id],
    queryFn: () => apiFetch<Property>(`/api/admin/properties/${id}`),
    enabled: id !== null,
  })
}

export function usePropertyDocuments(id: number | null) {
  return useQuery({
    queryKey: ['property-documents', id],
    queryFn: () => apiFetch<AttachedDocument[]>(`/api/admin/properties/${id}/documents`),
    enabled: id !== null,
  })
}

export function useSuggestedDocuments(id: number) {
  return useQuery({
    queryKey: ['property-suggested', id],
    queryFn: () => apiFetch<AttachedDocument[]>(`/api/admin/properties/${id}/suggested`),
  })
}

/** Creates a property when ``id`` is null, otherwise saves only the fields given. */
export function useSaveProperty() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, fields }: { id: number | null; fields: Partial<PropertyForm> }) =>
      id === null
        ? postOnce<Property>('/api/admin/properties', fields)
        : apiFetch<Property>(`/api/admin/properties/${id}`, { method: 'PATCH', body: JSON.stringify(fields) }),
    onSuccess: () => client.invalidateQueries(),
  })
}

export const documentFileUrl = (id: number) => `/api/admin/documents/${id}/file`
