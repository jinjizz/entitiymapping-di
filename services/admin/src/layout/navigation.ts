import {
  Activity, Building2, Cable, ClipboardCheck, Files, Gauge, Globe, Inbox, LayoutDashboard, LifeBuoy, ScrollText,
  Settings, Workflow,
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
  badge?: 'review' | 'enquiries'
}

export const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Work',
    items: [
      { to: '/', label: 'Overview', icon: LayoutDashboard, keywords: 'home dashboard summary' },
      { to: '/review', label: 'Review queue', icon: ClipboardCheck, badge: 'review', keywords: 'approve decide match' },
      { to: '/documents', label: 'Documents', icon: Files, keywords: 'pdf files' },
      { to: '/properties', label: 'Properties', icon: Building2, keywords: 'buildings listings' },
    ],
  },
  {
    title: 'Website',
    items: [
      { to: '/website', label: 'Website editor', icon: Globe, keywords: 'content pages words photos publish' },
      { to: '/enquiries', label: 'Enquiries', icon: Inbox, badge: 'enquiries', keywords: 'contact form leads tour' },
    ],
  },
  {
    title: 'Sources & matching',
    items: [
      { to: '/connectors', label: 'Connections', icon: Cable, keywords: 'sharepoint drive sources sync' },
      { to: '/model', label: 'Matching', icon: Gauge, keywords: 'threshold retrain quality settings' },
      { to: '/jobs', label: 'Runs', icon: Workflow, keywords: 'pipeline jobs schedule' },
    ],
  },
  {
    title: 'Admin',
    items: [
      { to: '/audit', label: 'Activity log', icon: ScrollText, keywords: 'audit history who did what' },
      { to: '/system', label: 'Platform', icon: Activity, keywords: 'health status services minio airflow opensearch postgres sign-in' },
      { to: '/settings', label: 'Settings', icon: Settings, keywords: 'sign-in sso access roles people keys' },
      { to: '/help', label: 'Help centre', icon: LifeBuoy, keywords: 'knowledge base guide roles' },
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
