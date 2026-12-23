import {
  Building2, Cable, ClipboardCheck, Files, Gauge, Globe, HeartPulse, House, Inbox, ScrollText, Settings, Workflow,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

import type { Me } from '../api/platform'
import { pageGuide } from '../help/knowledge'

/* The console's information architecture, in one place: the sidebar and the command palette both read it.
 * Who sees an item comes from the knowledge base (help/knowledge.ts), so the menu and the role guide agree. */

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  keywords?: string
  /** What the small mark beside the item counts. */
  mark?: 'review' | 'enquiries' | 'health'
}

export const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: '',
    items: [
      { to: '/', label: 'Home', icon: House, keywords: 'overview dashboard summary' },
      { to: '/review', label: 'Review', icon: ClipboardCheck, mark: 'review', keywords: 'approve decide match queue' },
      { to: '/documents', label: 'Documents', icon: Files, keywords: 'pdf files' },
      { to: '/properties', label: 'Properties', icon: Building2, keywords: 'buildings listings' },
    ],
  },
  {
    title: 'Website',
    items: [
      { to: '/website', label: 'Website editor', icon: Globe, keywords: 'content pages words photos publish' },
      { to: '/enquiries', label: 'Enquiries', icon: Inbox, mark: 'enquiries', keywords: 'contact form leads tour' },
    ],
  },
  {
    title: 'Automation',
    items: [
      { to: '/jobs', label: 'Runs', icon: Workflow, keywords: 'pipeline jobs schedule airflow' },
      { to: '/connectors', label: 'Sources', icon: Cable, keywords: 'connections sharepoint google drive sync' },
      { to: '/model', label: 'Matching', icon: Gauge, keywords: 'threshold retrain quality settings accuracy' },
    ],
  },
  {
    title: 'Admin',
    items: [
      { to: '/audit', label: 'Activity', icon: ScrollText, keywords: 'audit log history who did what' },
      { to: '/system', label: 'System health', icon: HeartPulse, mark: 'health', keywords: 'platform status services minio airflow opensearch postgres' },
      { to: '/settings', label: 'Settings', icon: Settings, keywords: 'sign-in sso access roles people keys' },
    ],
  },
]

/** Whether this person's role uses the page. Open demo mode (no session) shows everything. */
export function canOpen(path: string, me: Me | undefined): boolean {
  const role = me?.user?.role
  if (!role) return true
  return pageGuide(path)?.roles.includes(role as never) ?? false
}

/** The menu for this person: sections with only the pages their role uses; empty sections disappear. */
export function visibleSections(me: Me | undefined) {
  return NAV_SECTIONS.map((s) => ({ ...s, items: s.items.filter((i) => canOpen(i.to, me)) })).filter((s) => s.items.length)
}

/** Where a role lands after signing in: the first page it uses. */
export function homeFor(me: Me | undefined): string {
  return visibleSections(me)[0]?.items[0]?.to ?? '/help'
}
