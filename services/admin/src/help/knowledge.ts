/* The console's knowledge base: what each role is for, and for every page what it is, what you can do there and
 * who can use it. The "About this page" panel and the Help centre both read this file, so keep it in step when a
 * page or a button changes. Plain words only: the people reading it are leasing and operations staff. */

export type RoleId = 'ADMIN' | 'DOCUMENT_MANAGER' | 'WEBSITE_EDITOR'

export interface RoleGuide {
  id: RoleId
  label: string
  oneLine: string
  can: string[]
  cannot: string[]
}

/* Three roles on purpose: one person who runs it, one team per side (documents in, website out). */
export const ROLES: RoleGuide[] = [
  {
    id: 'ADMIN',
    label: 'Administrator',
    oneLine: 'Can do everything, plus people, sign-in and settings.',
    can: ['Everything both teams do', 'Give people a role or remove their access', 'Set up company sign-in and access keys'],
    cannot: ['Publish a document without a confident match or a person’s approval (nobody can)'],
  },
  {
    id: 'DOCUMENT_MANAGER',
    label: 'Documents team',
    oneLine: 'Brings documents in and checks the matches the system was not sure about.',
    can: ['Connect and test document sources', 'Confirm, correct or discard matches in the review queue',
      'Start a run, retrain the matcher or switch it back', 'Add and edit properties'],
    cannot: ['Edit the public website', 'Manage people or sign-in'],
  },
  {
    id: 'WEBSITE_EDITOR',
    label: 'Website team',
    oneLine: 'Looks after what visitors see: pages, properties and their documents, and enquiries.',
    can: ['Edit, preview and publish website pages', 'Add and edit properties, or take one off the website',
      'See a property’s documents and attach one', 'Answer enquiries from the contact form'],
    cannot: ['Change document sources or the matcher', 'Manage people or sign-in'],
  },
]

export interface PageGuide {
  path: string
  title: string
  purpose: string
  youCan: string[]
  roles: RoleId[]
  /** The page's tabs, in order, each with one line on what it holds. */
  tabs?: [string, string][]
  tip?: string
}

const ALL: RoleId[] = ['ADMIN', 'DOCUMENT_MANAGER', 'WEBSITE_EDITOR']
const DOCS: RoleId[] = ['ADMIN', 'DOCUMENT_MANAGER']

export const PAGES: PageGuide[] = [
  {
    path: '/',
    title: 'Overview',
    purpose: 'The state of the business in four numbers: how many listings show documents, how much filing runs on its own, what is waiting for a person, and new enquiries.',
    youCan: ['Click any number to open the page behind it', 'Check that nothing is public without approval (the green banner)',
      'Follow a document from collected to published'],
    roles: ALL,
    tabs: [['Process', 'The five steps every document goes through, with a count at each, and decisions per day for two weeks'],
      ['Documents', 'Documents by status and by type'], ['Activity', 'Recent runs, and for administrators recent decisions by people']],
    tip: 'Every number is counted from what the system recorded. Nothing on this page is an estimate.',
  },
  {
    path: '/review',
    title: 'Review queue',
    purpose: 'Documents the system was not sure about. A person decides which building each one belongs to.',
    youCan: ['Confirm the suggested building, or pick a different one', 'Point at a building’s name to see its photo and details',
      'Discard a document that should not be published', 'Open “Why this match” to see the evidence',
      'File one document under several buildings when it covers them all', 'Double-check automatic filings in the Spot checks lane'],
    roles: DOCS,
    tip: 'Nothing here is public until you confirm it. Your name is recorded on every decision. Press A to approve.',
  },
  {
    path: '/documents',
    title: 'Documents',
    purpose: 'Every file found in the connected sources, with its status and the building it belongs to.',
    youCan: ['Search and filter, then page through the results at the top of the list', 'Open a document to read it and see the buildings it may belong to',
      'Decide several at once'],
    roles: DOCS,
  },
  {
    path: '/properties',
    title: 'Properties',
    purpose: 'Every building, what visitors see about it, and the documents attached to it.',
    youCan: ['Add a building or edit its details', 'Take a building off the website or put it back',
      'Open a building to read its documents in a small viewer', 'Attach a suggested document with one click, or search for any other',
      'Filter by state (no public documents, documents waiting, hidden), city, or a document type the building has or is missing',
      'Sort by what needs attention, address, size, age or number of documents'],
    roles: ALL,
    tip: 'Attaching a document counts as a person’s approval. Only brochures, flyers, plans and photos ever go public; leases and reports stay internal.',
  },
  {
    path: '/connectors',
    title: 'Connections',
    purpose: 'Where documents come from: SharePoint, Google Drive, file shares or any system that speaks MCP.',
    youCan: ['Add a source and test it before it is used', 'Switch a source on or off', 'Start a sync'],
    roles: DOCS,
    tabs: [['Sources', 'Each connected place with its product logo, its status and how many documents came from it'],
      ['Read log', 'Every read the system made from your sources, page by page']],
    tip: 'A source is used only after its test passes. Passwords and keys are stored encrypted and never shown again.',
  },
  {
    path: '/website',
    title: 'Website editor',
    purpose: 'Change the words and photos on the public website. The page sits on the left like a document; its fields open on the right.',
    youCan: ['Point at a part of the page to see its name; click it to edit only that part', 'Click a heading or sentence and type over it',
      'Preview on computer, tablet or phone', 'Review every change, then publish', 'Restore an earlier version'],
    roles: ['ADMIN', 'WEBSITE_EDITOR'],
    tabs: [['Visual', 'Edit by clicking the page itself'], ['List', 'Every part of the page as a form, top to bottom']],
    tip: 'Saving keeps a draft only editors see. Visitors see changes only after Publish.',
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
    purpose: 'Each time the system collects, reads, matches or checks documents, that is a run. This is their history.',
    youCan: ['Start a full run, a collection only, or a fresh match of what is waiting', 'See which runs passed or failed and why',
      'Pause or resume the schedule'],
    roles: DOCS,
    tabs: [['Engine jobs', 'Runs started here or by the schedule, with live progress'],
      ['Scheduled (Airflow)', 'The automatic schedule: each run and its steps, run now, pause or resume']],
  },
  {
    path: '/model',
    title: 'Matching',
    purpose: 'How the system decides which building a document belongs to, and how well it is doing.',
    youCan: ['See how a document is decided, step by step', 'See which matcher is live; retrain it or switch back',
      'Change when a person must check a match', 'Read the data-quality checks'],
    roles: DOCS,
    tabs: [['How it works', 'The decision drawn out, the live matcher, and data quality'],
      ['Settings', 'Thresholds and timings you can change, each explained'],
      ['Calibration', 'For analysts: how accuracy changes with the auto-file threshold']],
    tip: 'A new matcher goes live only if it beats the current one on documents it has never seen.',
  },
  {
    path: '/audit',
    title: 'Activity log',
    purpose: 'Who did what and when: every decision, sign-in and settings change.',
    youCan: ['Filter by person or action', 'Page through the history'],
    roles: ['ADMIN'],
  },
  {
    path: '/system',
    title: 'Platform',
    purpose: 'Every service the platform runs on (database, document storage, search, scheduler, engine, sources and sign-in), what each one does here, and whether it is healthy.',
    youCan: ['See what is healthy and what needs attention', 'Open a service’s own console: Airflow, MinIO, the API reference',
      'See which document sources and sign-in providers are in use'],
    roles: ['ADMIN'],
    tabs: [['Services', 'Each service with its logo, what it is used for and its live status'],
      ['Engine workers', 'The workers matching documents right now, and what each is doing']],
  },
  {
    path: '/settings',
    title: 'Settings',
    purpose: 'Company sign-in, who has access and in which role, and access keys for other tools.',
    youCan: ['Set up Microsoft or Google sign-in and test it', 'Change someone’s role or remove their access', 'Create or revoke access keys'],
    roles: ['ADMIN'],
    tabs: [['Company sign-in', 'Microsoft and Google: paste the details, test, switch on'], ['Access & people', 'Who can sign in and their role'],
      ['Access keys for AI tools', 'Keys for assistants that read the data'], ['Settings history', 'Every settings change']],
  },
  {
    path: '/help',
    title: 'Help centre',
    purpose: 'What each role can do and a short guide to every page.',
    youCan: ['Pick a page on the left to read its guide, tabs and tip', 'Read about your role and the other two',
      'Search every guide, or show only the pages one role uses', 'Share a link to one page’s guide'],
    roles: ALL,
    tabs: [['Pages', 'Every page in the menu, one guide at a time'], ['Roles', 'The three roles and what each can and cannot do']],
  },
]

export const pageGuide = (pathname: string) =>
  PAGES.find((p) => (p.path === '/' ? pathname === '/' : pathname.startsWith(p.path)))

export const roleLabel = (id: string) => ROLES.find((r) => r.id === id)?.label ?? id
