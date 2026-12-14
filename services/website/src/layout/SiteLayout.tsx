import { ArrowUpRight, Clock, Mail, MapPin, Menu, Phone, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'

import { IS_PREVIEW, useSiteContent } from '../api/site'

export function Logo({ inverted = false }: { inverted?: boolean }) {
  return (
    <Link to="/" className="group flex items-center gap-3" aria-label="Northgate Industrial home">
      <svg viewBox="0 0 32 32" className="size-9" aria-hidden>
        <rect width="32" height="32" rx="7" fill={inverted ? '#ffffff' : '#0e2238'} fillOpacity={inverted ? 0.1 : 1} />
        <path d="M8 23V11l8-4 8 4v12h-5v-6h-6v6z" fill="#c0612b" />
      </svg>
      <span className="leading-none">
        <span className={cx('block font-display text-[17px] font-bold tracking-[0.16em]', inverted ? 'text-white' : 'text-ink')}>
          NORTHGATE
        </span>
        <span className={cx('mt-0.5 block text-[10px] font-medium tracking-[0.44em]', inverted ? 'text-white/55' : 'text-muted')}>
          INDUSTRIAL
        </span>
      </span>
    </Link>
  )
}

const NAV = [
  { to: '/', label: 'Properties', hash: '' },
  { to: '/#markets', label: 'Markets', hash: '#markets' },
  { to: '/#approach', label: 'Our approach', hash: '#approach' },
  { to: '/#contact', label: 'Contact', hash: '#contact' },
]

function ScrollManager() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (hash) {
      document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth' })
      return
    }
    window.scrollTo({ top: 0 })
  }, [pathname, hash])
  return null
}

function Header() {
  const [open, setOpen] = useState(false)
  const { pathname, hash } = useLocation()
  useEffect(() => {
    setOpen(false)
  }, [pathname, hash])
  return (
    <header className="sticky top-0 z-30 border-b border-line/80 bg-surface/90 backdrop-blur-md">
      <div className="mx-auto flex h-[72px] max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Logo />
        <nav className="hidden items-center gap-1 md:flex" aria-label="Primary">
          {NAV.map((item) => (
            <NavLink
              key={item.label}
              to={item.to}
              end
              className={() =>
                cx(
                  'rounded-md px-3 py-2 text-sm font-medium transition-colors',
                  pathname === '/' && hash === item.hash ? 'text-ink' : 'text-muted hover:text-ink',
                )
              }
            >
              {item.label}
            </NavLink>
          ))}
          <Link
            to="/#contact"
            className="ml-3 inline-flex h-10 items-center gap-1.5 rounded-lg bg-night px-4 text-sm font-semibold text-white shadow-card transition hover:bg-night-3"
          >
            Talk to leasing <ArrowUpRight className="size-4" aria-hidden />
          </Link>
        </nav>
        <button
          type="button"
          className="inline-flex size-10 items-center justify-center rounded-lg text-ink shadow-card md:hidden"
          onClick={() => setOpen((v) => !v)}
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
        >
          {open ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </div>
      {open && (
        <nav className="border-t border-line bg-surface px-4 py-3 md:hidden" aria-label="Mobile">
          {NAV.map((item) => (
            <Link key={item.label} to={item.to} className="block rounded-md px-3 py-2.5 text-sm font-medium text-ink-2 hover:bg-hover">
              {item.label}
            </Link>
          ))}
        </nav>
      )}
    </header>
  )
}

function Footer() {
  const site = useSiteContent()
  const contact = site?.company.contact
  return (
    <footer id="contact" className="scroll-mt-20 border-t border-line bg-surface">
      <div className="mx-auto grid max-w-7xl gap-12 px-4 py-16 sm:px-6 md:grid-cols-[1.5fr_1fr_1fr_1fr] lg:px-8">
        <div>
          <Logo />
          <p className="mt-5 max-w-sm text-sm leading-6 text-muted">{site?.company.footer.blurb}</p>
        </div>
        <div>
          <p className="eyebrow text-subtle">Leasing</p>
          <ul className="mt-4 space-y-3 text-sm text-ink-2">
            <li>
              <a href={`mailto:${contact?.email ?? ''}`} className="flex items-center gap-2.5 hover:text-copper-dark">
                <Mail className="size-4 text-copper" aria-hidden /> {contact?.email}
              </a>
            </li>
            <li>
              <a href={`tel:${(contact?.phone ?? '').replace(/[^+\d]/g, '')}`} className="flex items-center gap-2.5 hover:text-copper-dark">
                <Phone className="size-4 text-copper" aria-hidden /> {contact?.phone}
              </a>
            </li>
            <li className="flex items-center gap-2.5">
              <Clock className="size-4 text-copper" aria-hidden /> {contact?.hours}
            </li>
          </ul>
        </div>
        <div>
          <p className="eyebrow text-subtle">Office</p>
          <p className="mt-4 flex gap-2.5 text-sm leading-6 text-ink-2">
            <MapPin className="mt-1 size-4 shrink-0 text-copper" aria-hidden /> {contact?.office}
          </p>
        </div>
        <div>
          <p className="eyebrow text-subtle">Explore</p>
          <ul className="mt-4 space-y-3 text-sm text-ink-2">
            <li><Link to="/?docs=with#results" className="hover:text-copper-dark">Properties with documents</Link></li>
            <li><Link to="/?sort=SIZE_DESC#results" className="hover:text-copper-dark">Largest buildings</Link></li>
            <li><Link to="/?sort=NEWEST#results" className="hover:text-copper-dark">Newest construction</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-line bg-canvas">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-6 text-xs leading-5 text-muted sm:px-6 md:flex-row md:justify-between lg:px-8">
          <p className="max-w-3xl">{site?.company.footer.notice}</p>
          <p className="shrink-0">© {new Date().getFullYear()} Northgate Industrial</p>
        </div>
      </div>
    </footer>
  )
}

export function SiteLayout() {
  return (
    <div className="flex min-h-full flex-col bg-canvas">
      <ScrollManager />
      {IS_PREVIEW && (
        <div className="bg-copper px-4 py-1.5 text-center text-xs font-semibold tracking-wide text-white">
          PREVIEW · unpublished changes from the website editor
        </div>
      )}
      <Header />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
