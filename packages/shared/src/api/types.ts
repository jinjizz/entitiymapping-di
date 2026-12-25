export type DocStatus =
  | 'NEW'
  | 'EXTRACTED'
  | 'ERROR'
  | 'AUTO_ACCEPTED'
  | 'NEEDS_REVIEW'
  | 'CONFLICT'
  | 'REJECTED'
  | 'APPROVED'
  | 'DISCARDED'
  | 'SUPERSEDED'
  | 'SOURCE_REMOVED'

export const DOC_STATUSES: DocStatus[] = [
  'NEEDS_REVIEW', 'CONFLICT', 'AUTO_ACCEPTED', 'APPROVED', 'REJECTED', 'ERROR', 'DISCARDED', 'SUPERSEDED',
  'SOURCE_REMOVED',
]

export type ListingSort = 'RELEVANCE' | 'SIZE_DESC' | 'SIZE_ASC' | 'DOCS_DESC' | 'NEWEST'

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface Property {
  id: number
  pin: string
  property_code: string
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
  lat: number
  long: number
  full_address: string
  is_listed?: boolean
}

export interface ListingCard extends Property {
  published_documents: number
}

export interface PublishedDoc {
  id: number
  file_name: string
  doc_type: string
  page_count: number
  size_bytes: number
}

export interface ListingDetail {
  property: Property
  documents: PublishedDoc[]
}

export interface ListingFacets {
  cities: { city: string; count: number }[]
  min_sqft: number
  max_sqft: number
  properties: number
  properties_with_documents: number
  published_documents: number
}

export interface DocumentRow {
  id: number
  source_name: string
  folder: string
  file_name: string
  doc_type: string
  status: DocStatus
  error_code: string | null
  top_score: number | null
  top_property_code: string | null
  top_property_address: string | null
  top_property_id: number | null
  top_reason: string | null
  /** Where it is filed. The top match is only a suggestion until then. */
  filed_under: { property_id: number; property_code: string; address: string }[]
  updated_at: string
}

export interface Candidate {
  property_id: number
  rank: number
  score: number
  reason: string
  features: Record<string, unknown>
  property_code: string | null
  address: string | null
}

export interface Assignment {
  property_id: number
  method: 'AUTO' | 'HUMAN'
  score: number | null
  is_human_verified: boolean
  is_published: boolean
}

export interface AuditEntry {
  id: number
  document_name: string | null
  property_address: string | null
  document_id: number
  action: string
  actor: string
  method: string
  from_status: string | null
  to_status: string | null
  from_property_id: number | null
  to_property_id: number | null
  score: number | null
  note: string | null
  created_at: string
}

export interface DocumentDetail {
  document: DocumentRow
  rel_path: string
  page_count: number
  text_excerpt: string
  ocr_confidence?: number | null
  candidates: Candidate[]
  assignment: Assignment | null
  /** Usually one property; several when a person said the document covers them. */
  filed_under: { property_id: number; property_code: string; address: string }[]
  is_spot_check: boolean
  audit: AuditEntry[]
  lineage?: Lineage | null
}

export interface Lineage {
  source: string
  source_kind: string
  sha256: string
  stored_in: string | null
  object_key: string | null
  model_version: string | null
  policy_version: string | null
}

export interface Metrics {
  documents_total: number
  by_status: Record<string, number>
  by_doc_type: Record<string, number>
  listed_properties: number
  properties_with_public_docs: number
  listing_gaps: number
  published_documents: number
  human_decisions: number
  aliases_learned: number
  auto_match_rate: number
  review_queue_oldest_minutes: number
  published_without_approval: number
}

export interface Job {
  id: number
  kind: string
  status: string
  total: number
  done: number
  errors: number
  message: string | null
  created_at: string
  finished_at: string | null
}

export interface SourceInfo {
  id: number
  name: string
  kind: string
  root: string
  last_synced_at: string | null
  documents: number
  errors: number
  pending_review: number
  by_status: Record<string, number>
}

export interface CoverageRow {
  property: Property
  published_documents: number
  accepted_documents: number
  pending_review: number
  /** Types of the building's filed documents, for the row's small icons. */
  doc_types: string[]
}

export type PropertyState = 'all' | 'gaps' | 'waiting' | 'complete' | 'hidden'
export type PropertySort = 'attention' | 'address' | 'city' | 'documents' | 'size' | 'newest'

export interface PropertyFilters {
  q?: string
  state?: PropertyState
  city?: string
  doc_type?: string
  missing_type?: boolean
  sort?: PropertySort
}

export interface PropertyPage extends Page<CoverageRow> {
  facets: { states: Record<PropertyState, number>; cities: { city: string; count: number }[] }
}

export interface EngineWorker {
  worker_id: string
  hostname: string
  last_seen_seconds: number
  alive: boolean
  current_job_id: number | null
  jobs_completed: number
}

export interface SystemStatus {
  api: { healthy: boolean; version: string; /** The API reference is closed in production. */ reference: boolean }
  database: { healthy: boolean; dialect: string; detail?: string }
  engine: {
    mode: 'INLINE' | 'WORKER'
    healthy: boolean
    workers: EngineWorker[]
    queued_jobs: number
    sync_interval_seconds: number
  }
  search: { backend: string; healthy: boolean; detail: string }
  cache: { configured: boolean; healthy: boolean; detail: string }
  row_security: { active: boolean; detail: string }
  storage?: { kind: string; ok: boolean; location: string; error?: string }
  orchestrator?: { scheduler: string; healthy: boolean; detail: string; url?: string }
  checked_at: string
}

export interface CurvePoint {
  threshold: number
  accepted: number
  precision: number
  recall: number
}

export interface Evaluation {
  available: boolean
  labelled_documents?: number
  current_threshold?: number
  recommended_threshold_at_99?: number | null
  curve?: CurvePoint[]
  calibration_documents?: number
  holdout_documents?: number
  holdout_at_live?: CurvePoint | null
  holdout_at_recommended?: CurvePoint | null
  label_source?: string
}

export type PolicySettings = Record<string, number | string | string[]>
