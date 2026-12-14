import {
  Camera, ClipboardCheck, File, FileSpreadsheet, FileText, Landmark, LayoutGrid, Map, Megaphone, Receipt, Ruler, Scale,
  ScrollText,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

import { titleCase } from '../lib/format'

const ICONS: Record<string, LucideIcon> = {
  BROCHURE: FileText,
  FLYER: Megaphone,
  SITE_PLAN: Map,
  FLOOR_PLAN: LayoutGrid,
  AERIAL_PHOTO: Camera,
  LEASE: Scale,
  RENT_ROLL: FileSpreadsheet,
  TAX_BILL: Receipt,
  INSPECTION_REPORT: ClipboardCheck,
  TITLE_REPORT: Landmark,
  SURVEY: Ruler,
  ESTOPPEL: ScrollText,
}

const PUBLIC_LABELS: Record<string, string> = {
  BROCHURE: 'Marketing brochure',
  FLYER: 'Property flyer',
  SITE_PLAN: 'Site plan',
  FLOOR_PLAN: 'Floor plan',
  AERIAL_PHOTO: 'Aerial photography',
}

export function docTypeIcon(docType: string): LucideIcon {
  return ICONS[docType] ?? File
}

export function docTypeLabel(docType: string): string {
  return PUBLIC_LABELS[docType] ?? titleCase(docType)
}

export function DocTypeIcon({ docType, className }: { docType: string; className?: string }) {
  const Icon = docTypeIcon(docType)
  return <Icon className={className ?? 'size-4'} aria-hidden />
}
