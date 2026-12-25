// Project-page guide: a fixed set of questions with written answers. No input box, no network calls;
// every answer restates what the page and the README already say, so nothing here can drift into a claim.
(function () {
  const REPO = 'https://github.com/jinjizz/entitiymapping-di'

  const TOPICS = [
    {
      title: 'The basics',
      items: [
        {
          q: 'What is PropDocs Resolver?',
          a: `<p>A system that takes every document from your repositories (SharePoint, Google Drive, network shares or any
            MCP server), reads each PDF, and works out which entity it belongs to: in the demo, which industrial building.</p>
            <p>Confident matches are filed on their own. Anything uncertain goes to a person. Only approved, public-safe
            documents reach the public listings website.</p>`,
          link: ['#how', 'See how it works'],
        },
        {
          q: 'What problem does it solve?',
          a: `<p>Property teams keep brochures, plans, leases and reports in many places, badly named. Someone has to
            decide which building each file belongs to before it can go on the website.</p>
            <p>PropDocs does that work at scale and explains every decision, so people only look at the hard cases.</p>`,
          link: ['#scale', 'Built for scale'],
        },
        {
          q: 'Who uses it?',
          a: `<p>Three roles, enforced on the server, not just hidden in the menu:</p>
            <ul><li><b>Administrator</b>: everything, including the activity log, platform status and settings.</li>
            <li><b>Documents team</b>: checks matches in the review queue and runs the engine.</li>
            <li><b>Website team</b>: keeps buildings and website pages current.</li></ul>`,
          link: ['#product', 'See the console'],
        },
        {
          q: 'What do the three parts look like?',
          a: `<ul><li><b>The console</b> for staff: home, review, documents, properties, website editor,
            runs, sources, matching and help. It works on a phone too.</li>
            <li><b>The public website</b>: listings that show only verified documents.</li>
            <li><b>The engine</b>: workers that read, match and check documents on a schedule.</li></ul>`,
          link: ['#product', 'Screenshots'],
        },
      ],
    },
    {
      title: 'Trust and matching',
      items: [
        {
          q: 'Can a wrong document end up on the public site?',
          a: `<p>It is built to make that rare, and to notice when it happens. A document is published only when it was
            matched confidently or approved by a person, and only if it is a public type (brochures, flyers, plans, photos).</p>
            <p>A confident match can still be wrong. So a document that names another of your buildings without saying why
            always goes to a person, and one automatic filing in twenty is picked at random for someone to confirm.</p>`,
          link: ['#whose', 'The hard part'],
        },
        {
          q: 'How does it decide which building a document belongs to?',
          a: `<p>It reads the PDF or scan, works out whose address each one is (the building, the landlord's office, a
            comparable), scores the likely buildings, then decides:</p>
            <ul><li>a clear winner with nothing unexplained is filed automatically;</li>
            <li>likely but not sure, or two buildings nearly tied, goes to a person;</li>
            <li>no good match is set aside and kept for the record.</li></ul>`,
          link: ['#how', 'How it works'],
        },
        {
          q: 'Can I see why it made a decision?',
          a: `<p>Yes. Reviewers see the evidence in plain sentences next to the PDF ("the street address inside the document
            matches", "a code one typo away appears"). The match weights are one click away.</p>
            <p>Every decision also records the matcher version and thresholds it used, so you can answer "why did it say
            this in March" after any number of retrains.</p>`,
          link: ['#product', 'Review in plain language'],
        },
        {
          q: 'Does it learn?',
          a: `<p>Yes. Every approval and correction becomes training data and, where useful, an alias. A retrained matcher
            only goes live if it beats the current one on documents it has never seen, without losing precision.
            Rollback is one click.</p>`,
          link: ['#platform', 'Champion and challenger'],
        },
        {
          q: 'How good are the numbers on this page?',
          a: `<p>They come from a <b>synthetic</b> benchmark: 3,800 documents of 19 kinds, in wording never used
            to tune the matcher. It has not met real documents yet.</p>
            <p>Your own number comes from the spot checks in the console, which say how often it was right and how much
            that proves.</p>`,
          link: ['#results', 'Results'],
        },
      ],
    },
    {
      title: 'Sources, MCP and security',
      items: [
        {
          q: 'Which document sources does it connect to?',
          a: `<p>Microsoft SharePoint, Google Drive, mounted network shares, and any MCP server. Any MCP server can be
            discovered from the console and its tools mapped onto the source contract, without code.</p>`,
          link: ['#mcp', 'MCP native'],
        },
        {
          q: 'What is MCP used for here?',
          a: `<p>Two ways:</p>
            <ul><li><b>Sources in</b>: the connectors service reads repositories over MCP. It is the only process that
            can read a repository or decrypt its credentials.</li>
            <li><b>Answers out</b>: a platform MCP server lets Claude or any agent search properties, look at the review
            queue and explain a match.</li></ul>
            <p>Every MCP tool on both servers is read-only.</p>`,
          link: ['#mcp', 'The tools'],
        },
        {
          q: 'How are credentials and access protected?',
          a: `<ul><li>Secrets are encrypted on arrival and never sent back to the browser or written to logs.</li>
            <li>Roles are checked on the server for every console area.</li>
            <li>People sign in with Microsoft, Google, any OpenID Connect directory or SAML, with a second step if you want one.
            Signing someone out works at once.</li>
            <li>The database itself hides unpublished documents from the website, and the history can only be added to.</li>
            <li>Outbound calls to MCP servers pass an egress guard: no cloud metadata, no link-local addresses, private
            hosts only by name.</li></ul>`,
          link: ['#enterprise', 'Built to be run'],
        },
      ],
    },
    {
      title: 'Running it',
      items: [
        {
          q: 'How do I run it myself?',
          a: `<p>For the demo, with Docker installed, clone the repository and run <code>docker compose up -d --build</code>.</p>
            <ul><li>Public site: <code>http://localhost:8080</code></li>
            <li>Console: <code>http://localhost:8081</code> (one-click demo accounts, one per role)</li>
            <li>API reference: <code>http://localhost:8000/docs</code></li></ul>`,
          link: ['#yours', 'Your data'],
        },
        {
          q: 'What do I need to use it with my own documents?',
          a: `<p>A CSV with a code and an address per building, and read access to where the documents are. Column names and
            code formats are recognised by themselves.</p>
            <p>It works outside the United States: any postcode format, and scans in over 100 languages.</p>`,
          link: ['#yours', 'Your data'],
        },
        {
          q: 'Does it run on Kubernetes?',
          a: `<p>Yes, with a Helm chart: autoscaling, network policies and daily backups. It was tried on a three-node test
            cluster, not yet on a real cloud. One server with Docker and automatic HTTPS works too.</p>`,
          link: [REPO + '/blob/main/docs/KUBERNETES.md', 'Kubernetes guide'],
        },
        {
          q: 'How much can it handle?',
          a: `<p>With 200,000 synthetic documents on one four-core machine, the website answered 320 requests a second, 95% of
            them within 71 ms. Read it as "this shape works", not as a promise for your hardware.</p>`,
          link: [REPO + '/blob/main/docs/ENTERPRISE_READINESS.md#numbers', 'How it was measured'],
        },
        {
          q: 'What is it built with?',
          a: `<p>FastAPI and Python 3.11, React 19 with Tailwind, PostgreSQL, OpenSearch, MinIO for file storage, Apache
            Airflow for schedules, and MCP for sources and agents. Each part does one job and can be replaced.</p>`,
          link: ['#platform', 'Data platform'],
        },
        {
          q: 'Where is the code?',
          a: `<p>On GitHub, under the Apache 2.0 licence, with a setup guide, a handoff, security and operations guides, the architecture, the benchmark and an end-to-end journey.</p>`,
          link: [REPO, 'Open the repository on GitHub'],
        },
        {
          q: 'What is planned next?',
          a: `<ul><li>A run on real documents, measured by the spot checks.</li>
            <li>Reading only what changed from SharePoint and Drive, for very large libraries.</li>
            <li>Approval by two people for sensitive document types.</li></ul>`,
          link: ['#next', 'Roadmap'],
        },
      ],
    },
  ]

  const ICON = {
    chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"/><path d="M12 17h.01"/><circle cx="12" cy="12" r="10"/></svg>',
    close: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    up: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m18 15-6-6-6 6"/></svg>',
    next: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>',
    back: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>',
  }

  TOPICS.forEach((t) => t.items.forEach((item) => { item.topic = t.title }))
  const ALL = TOPICS.flatMap((t) => t.items)

  const stack = document.createElement('div')
  stack.className = 'fab-stack'
  stack.innerHTML = `
    <button class="fab fab-top" type="button" aria-label="Back to top" title="Back to top" hidden>${ICON.up}</button>
    <button class="fab fab-guide" type="button" aria-expanded="false" aria-controls="guide">${ICON.chat}<span class="fab-label">Questions?</span></button>`
  const panel = document.createElement('div')
  panel.className = 'guide'
  panel.id = 'guide'
  panel.hidden = true
  panel.setAttribute('role', 'dialog')
  panel.setAttribute('aria-label', 'Project guide')
  panel.innerHTML = `
    <div class="guide-head">
      <span class="tile"><svg width="16" height="16" viewBox="0 0 32 32" aria-hidden="true"><path d="M9 6h9.5a7 7 0 0 1 0 14H14v6H9zm5 5v4h4.5a2 2 0 0 0 0-4z" fill="#1447e6"/></svg></span>
      <div><h2>Project guide</h2><p>Pick a question. Answers come from this page and the README.</p></div>
      <button class="guide-close" type="button" aria-label="Close guide">${ICON.close}</button>
    </div>
    <div class="guide-body" tabindex="-1"></div>
    <div class="guide-foot">Written answers only. Nothing you click is sent anywhere.</div>`
  document.body.append(panel, stack)

  const body = panel.querySelector('.guide-body')
  const toTop = stack.querySelector('.fab-top')
  const toggle = stack.querySelector('.fab-guide')

  function questionButton(item) {
    return `<button class="guide-q" type="button" data-q="${ALL.indexOf(item)}"><span>${item.q}</span>${ICON.next}</button>`
  }
  function showList() {
    body.innerHTML = TOPICS.map((t) => `<div class="guide-topic">${t.title}</div>${t.items.map(questionButton).join('')}`).join('')
    body.scrollTop = 0
  }
  function showAnswer(index) {
    const item = ALL[index]
    const [href, label] = item.link
    const external = href.startsWith('http')
    const related = ALL.filter((other) => other.topic === item.topic && other !== item).slice(0, 3)
    body.innerHTML = `
      <button class="guide-back" type="button">${ICON.back}All questions</button>
      <article class="guide-answer"><h3>${item.q}</h3>${item.a}
        <a class="guide-link" href="${href}"${external ? ' target="_blank" rel="noreferrer"' : ''} data-close>${label} ${ICON.next.replace('<svg', '<svg width="14" height="14"')}</a>
      </article>
      ${related.length ? `<div class="guide-related"><div class="guide-topic">Related</div>${related.map(questionButton).join('')}</div>` : ''}`
    body.scrollTop = 0
    body.focus({ preventScroll: true })
  }
  function setOpen(open) {
    panel.hidden = !open
    toggle.setAttribute('aria-expanded', String(open))
    if (open) { showList(); body.focus({ preventScroll: true }) } else toggle.focus({ preventScroll: true })
  }

  toggle.addEventListener('click', () => setOpen(panel.hidden))
  panel.querySelector('.guide-close').addEventListener('click', () => setOpen(false))
  body.addEventListener('click', (event) => {
    const q = event.target.closest('[data-q]')
    if (q) return showAnswer(Number(q.dataset.q))
    if (event.target.closest('.guide-back')) return showList()
    const link = event.target.closest('[data-close]')
    if (link && link.getAttribute('href').startsWith('#')) setOpen(false)
  })
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !panel.hidden) setOpen(false) })

  toTop.addEventListener('click', () => window.scrollTo({ top: 0 }))
  const onScroll = () => { toTop.hidden = window.scrollY < 600 }
  window.addEventListener('scroll', onScroll, { passive: true })
  onScroll()
})()
