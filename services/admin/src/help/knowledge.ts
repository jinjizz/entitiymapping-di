/* The console's knowledge base: what each role is for, and for every page what it is, what you can do there and
 * who can use it. The "About this page" panel and the Help centre both read this file, so keep it in step when a
 * page or a button changes. Plain words only: the people reading it are leasing and operations staff. */

export type RoleId = 'ADMIN' | 'DOCUMENT_MANAGER' | 'REVIEWER' | 'WEBSITE_EDITOR' | 'VIEWER'

export interface RoleGuide {
  id: RoleId
  label: string
  oneLine: string
  can: string[]
  cannot: string[]
}

export const ROLES: RoleGuide[] = [
  {
    id: 'ADMIN',
    label: 'Administrator',
    oneLine: 'Runs the console: people, sign-in, settings, and anything the other roles do.',
    can: ['Everything below', 'Give people roles or remove their access', 'Set up company sign-in and access keys',
      'Change matching settings and switch the matcher back'],
    cannot: ['Publish a document without a confident match or a person’s approval (nobody can)'],
  },
  {
    id: 'DOCUMENT_MANAGER',
    label: 'Documents manager',
    oneLine: 'Keeps documents flowing in: sources, connections, matching and scheduled runs.',
    can: ['Connect and test document sources', 'Start a sync or a full run', 'Retrain the matcher or switch back',
      'Review matches, like a reviewer'],
    cannot: ['Edit the public website', 'Manage people or sign-in settings'],
  },
  {
    id: 'REVIEWER',
    label: 'Reviewer',
    oneLine: 'Decides the documents the system was not sure about.',
    can: ['Confirm, correct or discard matches in the review queue', 'Look up documents and properties',
      'See why the system suggested a building'],
    cannot: ['Change sources, settings or the website'],
  },
  {
    id: 'WEBSITE_EDITOR',
    label: 'Website editor',
    oneLine: 'Looks after the public website’s words and photos, and answers website enquiries.',
    can: ['Edit, preview and publish website pages', 'Restore an earlier version of a page',
      'Work through enquiries from the contact form'],
    cannot: ['See or decide documents', 'Change sources or settings'],
  },
  {
    id: 'VIEWER',
    label: 'Viewer',
    oneLine: 'Can look around the console but cannot change anything.',
    can: ['Read documents, properties, runs and the activity log'],
    cannot: ['Make any change'],
  },
]

export interface PageGuide {
  path: string
  title: string
  purpose: string
  youCan: string[]
  roles: RoleId[]
  tip?: string
}

const ALL: RoleId[] = ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER', 'WEBSITE_EDITOR', 'VIEWER']

export const PAGES: PageGuide[] = [
  {
    path: '/',
    title: 'Overview',
    purpose: 'A summary of where every document is: waiting for review, published, or set aside.',
    youCan: ['See how many documents are waiting for a person', 'Jump to the review queue', 'Spot a run that failed'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER', 'VIEWER'],
  },
  {
    path: '/review',
    title: 'Review queue',
    purpose: 'Documents the system was not sure about. A person decides which building each one belongs to.',
    youCan: ['Confirm the suggested building', 'Pick a different building', 'Discard a document that should not be published',
      'Open “Why this match” to see the evidence'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER'],
    tip: 'Nothing here is public until you confirm it. Your name is recorded on every decision.',
  },
  {
    path: '/documents',
    title: 'Documents',
    purpose: 'Every file found in the connected sources, with its status and the building it belongs to.',
    youCan: ['Search and filter documents', 'Open a document and follow its journey to the website', 'Decide several at once'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER', 'VIEWER'],
  },
  {
    path: '/properties',
    title: 'Properties',
    purpose: 'The buildings on the public website and how many documents each has.',
    youCan: ['Find a building by address or code', 'See which buildings still have no documents'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER', 'VIEWER'],
  },
  {
    path: '/connectors',
    title: 'Connections',
    purpose: 'Where documents come from: SharePoint, Google Drive, file shares or another system.',
    youCan: ['Add a source and test it before it is used', 'Start a sync', 'See every read the system made'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER'],
    tip: 'A source is used only after its test passes. Passwords and keys are stored encrypted and never shown again.',
  },
  {
    path: '/website',
    title: 'Website editor',
    purpose: 'Change the words and photos on the public website, preview them, then publish.',
    youCan: ['Click a part of the page to edit it', 'Preview on computer, tablet or phone', 'Review every change before publishing',
      'Restore an earlier version'],
    roles: ['ADMIN', 'WEBSITE_EDITOR'],
    tip: 'Saving keeps a draft only you and other editors see. Visitors see changes only after Publish.',
  },
  {
    path: '/enquiries',
    title: 'Enquiries',
    purpose: 'Messages sent from the website’s contact form and “Request a tour” buttons.',
    youCan: ['Read each enquiry', 'Mark it contacted or closed', 'Keep a short internal note'],
    roles: ['ADMIN', 'WEBSITE_EDITOR'],
  },
  {
    path: '/jobs',
    title: 'Runs',
    purpose: 'Each time the system syncs, reads, matches or checks documents, it is a run. This is their history.',
    youCan: ['See which runs passed or failed and why', 'Start a run by hand'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER', 'VIEWER'],
  },
  {
    path: '/model',
    title: 'Matching',
    purpose: 'How the system decides which building a document belongs to, and how well it is doing.',
    youCan: ['See the live matcher in plain words', 'Retrain it or switch back', 'Change when a person must check a match',
      'Read the data-quality checks'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER', 'VIEWER'],
    tip: 'A new matcher goes live only if it beats the current one on documents it has never seen.',
  },
  {
    path: '/audit',
    title: 'Activity log',
    purpose: 'Who did what and when: every decision, sign-in and settings change.',
    youCan: ['Filter by person or action', 'Page through the history'],
    roles: ['ADMIN', 'DOCUMENT_MANAGER', 'REVIEWER', 'VIEWER'],
  },
  {
    path: '/system',
    title: 'System status',
    purpose: 'Whether each part of the system is running: database, search, storage, scheduler.',
    youCan: ['See what is healthy and what needs attention'],
    roles: ALL,
  },
  {
    path: '/settings',
    title: 'Settings',
    purpose: 'Company sign-in, who has access and in which role, and access keys for other tools.',
    youCan: ['Set up Microsoft or Google sign-in', 'Change someone’s role or remove their access', 'Create or revoke access keys'],
    roles: ['ADMIN'],
  },
  {
    path: '/help',
    title: 'Help centre',
    purpose: 'What each role can do and a short guide to every page.',
    youCan: ['Read about your role', 'Find the right page for a task'],
    roles: ALL,
  },
]

export const pageGuide = (pathname: string) =>
  PAGES.find((p) => (p.path === '/' ? pathname === '/' : pathname.startsWith(p.path)))

export const roleLabel = (id: string) => ROLES.find((r) => r.id === id)?.label ?? id
