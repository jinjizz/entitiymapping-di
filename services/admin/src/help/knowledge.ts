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
    can: ['Connect and test document sources', 'Decide on the documents PropDocs was not sure about',
      'Start or pause runs, and let PropDocs learn', 'Add and edit properties'],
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
    title: 'Home',
    purpose: 'What needs you right now, how the last run went, and the numbers that say how the filing is going.',
    youCan: ['Work down the list at the top; each line opens the place to deal with it', 'Check for new files straight away',
      'Click any number to see the documents behind it'],
    roles: ALL,
    tip: 'When the list at the top is empty, nothing is waiting for you. Every number is counted from what was recorded, never estimated.',
  },
  {
    path: '/review',
    title: 'Review',
    purpose: 'Documents PropDocs was not sure about. You say which property each one belongs to.',
    youCan: ['Read the document and the reasons, then file it with one button', 'Pick another property, or file it under several',
      'Discard what is not a property document', 'Switch to a list to decide many at once', 'Press A to accept the first suggestion, J and K to move'],
    roles: DOCS,
    tabs: [['Not sure', 'Something points to a property, but not enough'], ['Conflicts', 'Two documents claim the same place, such as two leases for one building'],
      ['Double-check', 'Documents it filed on its own, picked at random, for you to confirm']],
    tip: 'Every decision teaches PropDocs. After a while it asks you less.',
  },
  {
    path: '/documents',
    title: 'Documents',
    purpose: 'Every file found in your sources, and the property it belongs to.',
    youCan: ['Search by file name, address or property code', 'Show only one status, type or source', 'Open a document to read it, move it or see its history',
      'Tick several and decide them together'],
    roles: DOCS,
    tip: '“Maybe” before an address means it is only a suggestion. The document is not filed yet.',
  },
  {
    path: '/properties',
    title: 'Properties',
    purpose: 'Every building, its documents, and what visitors to the website see.',
    youCan: ['Open a building to read its documents', 'Attach a document to it', 'Add a building or change its details', 'Hide a building from the website',
      'Find buildings with no public documents'],
    roles: ALL,
    tip: 'Attaching a document counts as a person’s approval. Only brochures, flyers, plans and photos ever go public; leases and reports stay internal.',
  },
  {
    path: '/website',
    title: 'Website editor',
    purpose: 'Change the words and photos on the public website by clicking on the page itself.',
    youCan: ['Click a part of the page to edit it, or type over a heading', 'See it as on a computer, tablet or phone',
      'Compare before and after, then publish', 'Go back to an earlier version'],
    roles: ['ADMIN', 'WEBSITE_EDITOR'],
    tabs: [['Visual', 'Edit by clicking the page'], ['List', 'Every part of the page as a form']],
    tip: 'A draft is seen only by editors. Visitors see it after you publish.',
  },
  {
    path: '/enquiries',
    title: 'Enquiries',
    purpose: 'People who wrote to you through the website.',
    youCan: ['Read a message and reply by email or phone', 'Mark it contacted or closed', 'Keep a note for your colleagues'],
    roles: ['ADMIN', 'WEBSITE_EDITOR'],
  },
  {
    path: '/jobs',
    title: 'Runs',
    purpose: 'A run is one trip through your sources: collect new files, match them, check the result. They start by themselves.',
    youCan: ['See the last run step by step, and what each step did', 'Start a run now', 'Pause or resume the schedule', 'Open an old run to see what happened',
      'When a run fails, read what went wrong and what to do'],
    roles: DOCS,
    tabs: [['Documents', 'Collecting and filing, several times an hour'], ['Learning', 'Learning from your team’s decisions, once a week']],
    tip: 'PropDocs or Apache Airflow keeps the schedule; an administrator chooses in Settings. If Airflow is down, Run now still works.',
  },
  {
    path: '/connectors',
    title: 'Sources',
    purpose: 'Where your documents come from: SharePoint, Google Drive, shared folders, or anything that speaks MCP.',
    youCan: ['Add a source and test it before it is used', 'Switch a source on or off', 'See everything that was read, and when'],
    roles: DOCS,
    tabs: [['Sources', 'Each connected place and how many documents came from it'], ['Read log', 'Every file read, with the time it took']],
    tip: 'PropDocs only reads. Passwords and keys are stored encrypted and never shown again. If one source is down, the others carry on.',
  },
  {
    path: '/model',
    title: 'Matching',
    purpose: 'How well PropDocs files documents on its own, and what you can change about it.',
    youCan: ['See how often it was right on your own documents', 'Let it learn from your team’s decisions', 'Go back to the fixed rules',
      'Decide how sure it must be before it files on its own'],
    roles: DOCS,
    tabs: [['Results', 'How often it is right, what it has learned, and the safety checks'], ['How it decides', 'The steps every document goes through'],
      ['Settings', 'What you can change, each with an explanation'], ['For analysts', 'How accuracy changes with the threshold']],
    tip: 'What it learned goes live only if it does better on documents it has never seen.',
  },
  {
    path: '/audit',
    title: 'Activity',
    purpose: 'Every decision about a document, by PropDocs or by a person, and when it was made.',
    youCan: ['Show only people’s decisions, or only PropDocs’', 'Find everything one person did', 'Open the document behind a line'],
    roles: ['ADMIN'],
  },
  {
    path: '/system',
    title: 'System health',
    purpose: 'Whether everything PropDocs depends on is working. The first line is the answer; the list is the detail.',
    youCan: ['See what is broken and what it means', 'See whether the database itself guards unpublished documents', 'Open Airflow or MinIO'],
    roles: ['ADMIN'],
  },
  {
    path: '/settings',
    title: 'Settings',
    purpose: 'How PropDocs is set up, who can sign in, and which AI tools may read the data.',
    youCan: ['Change how often runs start, the Airflow password, storage, search and DataHub, without touching a server',
      'Connect Microsoft, Google, or any directory that speaks OpenID Connect or SAML, and test it first', 'Give someone a role, sign them out everywhere, or remove their access; it holds from their next click',
      'Ask for a second step at sign-in, and reset it for a lost phone', 'Let the company directory add and remove people by itself', 'Create or cancel a key for an AI tool'],
    roles: ['ADMIN'],
    tabs: [['Configuration', 'What PropDocs talks to, and how often it works. Each part is tested before it is saved'], ['Sign-in', 'Company accounts: Microsoft, Google, OpenID Connect and SAML'], ['People', 'Who has access, their role, their open browsers, and the directory that keeps the list'], ['AI tools', 'Keys for assistants that read the data'],
      ['History', 'Every change to the settings']],
    tip: 'If a test fails, nothing is saved and the old setup keeps working. Passwords are stored encrypted and never shown again.',
  },
  {
    path: '/help',
    title: 'Help',
    purpose: 'A short guide to every page, and what each role can do.',
    youCan: ['Pick a page to read its guide', 'Search every guide', 'See what the three roles can and cannot do'],
    roles: ALL,
    tabs: [['Pages', 'Every page, one guide at a time'], ['Roles', 'What each role can and cannot do']],
  },
]

export const pageGuide = (pathname: string) =>
  PAGES.find((p) => (p.path === '/' ? pathname === '/' : pathname.startsWith(p.path)))

export const roleLabel = (id: string) => ROLES.find((r) => r.id === id)?.label ?? id
