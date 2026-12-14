import {
  Activity, Building2, Cable, ClipboardCheck, Files, Gauge, Globe, LayoutDashboard, ScrollText, Settings, Workflow,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

/* The console's information architecture, in one place: the sidebar and the command palette both read it. */

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  keywords?: string
  badge?: 'review'
}

export const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Operate',
    items: [
      { to: '/', label: 'Overview', icon: LayoutDashboard, keywords: 'home dashboard lifecycle' },
      { to: '/review', label: 'Review queue', icon: ClipboardCheck, badge: 'review', keywords: 'approve conflicts' },
      { to: '/documents', label: 'Documents', icon: Files, keywords: 'pdf files' },
    ],
  },
  {
    title: 'Catalogue',
    items: [
      { to: '/properties', label: 'Properties', icon: Building2, keywords: 'buildings listings' },
      { to: '/connectors', label: 'Connectors', icon: Cable, keywords: 'sharepoint drive mcp sources' },
    ],
  },
  {
    title: 'Publish',
    items: [{ to: '/website', label: 'Website editor', icon: Globe, keywords: 'content cms site' }],
  },
  {
    title: 'Engine',
    items: [
      { to: '/jobs', label: 'Jobs', icon: Workflow, keywords: 'pipeline runs' },
      { to: '/model', label: 'Matching', icon: Gauge, keywords: 'threshold calibration settings retrain quality model' },
    ],
  },
  {
    title: 'Governance',
    items: [
      { to: '/audit', label: 'Audit log', icon: ScrollText, keywords: 'history decisions' },
      { to: '/system', label: 'System status', icon: Activity, keywords: 'health' },
      { to: '/settings', label: 'Settings', icon: Settings, keywords: 'sso entra google access tokens mcp' },
    ],
  },
]
