import { ArrowUpRight, Clock, Mail, MapPin, Menu, Phone, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'

import { IS_PREVIEW, useFill, useSiteContent } from '../api/site'
import { NavSearch } from '../components/NavSearch'
import { PHOTOS } from '../lib/photos'
import { usePreviewEditing } from '../lib/preview'

export function Logo({ inverted = false }: { inverted?: boolean }) {
  return (
    <Link to="/" className="group flex items-center gap-3" aria-label="Northgate Industrial home">
      <svg viewBox="0 0 32 32" className="size-9" aria-hidden>
        <rect width="32" height="32" rx="7" fill={inverted ? '#ffffff' : '#0e2238'} fillOpacity={inverted ? 0.1 : 1} />
        <path d="M7 24V14.5L13 9.5V14.5L19 9.5V14.5L25 9.5V24H19.5V19H12.5V24Z" fill="#d9753f" />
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
  { to: '/', label: 'Properties' },
  { to: '/markets', label: 'Markets' },
  { to: '/about', label: 'About' },
  { to: '/contact', label: 'Contact' },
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

/** Past this many pixels the header lifts into a floating rounded bar, so search and navigation stay in reach. */
const FLOAT_AFTER_PX = 24

function useScrolledPast(threshold: number) {
  const [past, setPast] = useState(false)
  useEffect(() => {
    const onScroll = () => setPast(window.scrollY > threshold)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [threshold])
  return past
}

function Header() {
  const [open, setOpen] = useState(false)
  const floating = useScrolledPast(FLOAT_AFTER_PX)
  const { pathname, hash } = useLocation()
  useEffect(() => {
    setOpen(false)
  }, [pathname, hash])
  return (
    <header className={cx('sticky top-0 z-30 motion-safe:transition-[padding] motion-safe:duration-300', floating && 'px-2 pt-2 sm:px-4 sm:pt-3')}>
      <div
        className={cx(
          'mx-auto border-line/80 backdrop-blur-md motion-safe:transition-all motion-safe:duration-300 motion-safe:ease-out',
          floating
            ? 'max-w-6xl rounded-2xl border bg-surface/85 shadow-panel'
            : 'max-w-none rounded-none border-b bg-surface/90',
        )}
      >
        <div
          className={cx(
            'mx-auto flex max-w-7xl items-center gap-4 px-4 motion-safe:transition-[height] motion-safe:duration-300 sm:px-6 lg:px-8',
            floating ? 'h-16' : 'h-[72px]',
          )}
        >
          <Logo />
          <NavSearch className="ml-auto hidden w-full max-w-xs md:block lg:ml-6 xl:max-w-sm" />
          <nav className="ml-auto hidden items-center gap-1 lg:flex" aria-label="Primary">
            {NAV.map((item) => (
              <NavLink
                key={item.label}
                to={item.to}
                end
                className={({ isActive }) =>
                  cx(
                    'rounded-md px-3 py-2 text-sm font-medium whitespace-nowrap transition-colors',
                    isActive ? 'text-ink' : 'text-muted hover:text-ink',
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
            <Link
              to="/contact"
              className="ml-3 inline-flex h-10 items-center gap-1.5 rounded-full bg-night px-4 text-sm font-semibold whitespace-nowrap text-white shadow-card transition hover:bg-night-3"
            >
              Talk to leasing <ArrowUpRight className="size-4" aria-hidden />
            </Link>
          </nav>
          <button
            type="button"
            className="ml-auto inline-flex size-10 shrink-0 items-center justify-center rounded-lg text-ink shadow-card md:ml-0 lg:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
          >
            {open ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>
        </div>
        {open && (
          <nav className="border-t border-line px-4 py-3 lg:hidden" aria-label="Mobile">
            <NavSearch className="mb-2 md:hidden" onSearch={() => setOpen(false)} />
            {NAV.map((item) => (
              <Link key={item.label} to={item.to} className="block rounded-md px-3 py-2.5 text-sm font-medium text-ink-2 hover:bg-hover">
                {item.label}
              </Link>
            ))}
          </nav>
        )}
      </div>
    </header>
  )
}

function Footer() {
  const site = useSiteContent()
  const contact = site?.company.contact
  return (
    <footer id="contact" data-edit="company.footer" className="scroll-mt-20 bg-night text-white">
      <div className="mx-auto grid max-w-7xl gap-12 px-4 py-16 sm:px-6 md:grid-cols-[1.5fr_1fr_1fr_1fr] lg:px-8">
        <div>
          <Logo inverted />
          <p className="mt-5 max-w-sm text-sm leading-6 text-white/60">{site?.company.footer.blurb}</p>
        </div>
        <div>
          <p className="eyebrow text-white/45">Leasing</p>
          <ul data-edit="company.contact" className="mt-4 space-y-3 text-sm text-white/80">
            <li>
              <a href={`mailto:${contact?.email ?? ''}`} className="flex items-center gap-2.5 hover:text-white">
                <Mail className="size-4 text-copper" aria-hidden /> {contact?.email}
              </a>
            </li>
            <li>
              <a href={`tel:${(contact?.phone ?? '').replace(/[^+\d]/g, '')}`} className="flex items-center gap-2.5 hover:text-white">
                <Phone className="size-4 text-copper" aria-hidden /> {contact?.phone}
              </a>
            </li>
            <li className="flex items-center gap-2.5">
              <Clock className="size-4 text-copper" aria-hidden /> {contact?.hours}
            </li>
          </ul>
        </div>
        <div>
          <p className="eyebrow text-white/45">Office</p>
          <p className="mt-4 flex gap-2.5 text-sm leading-6 text-white/80">
            <MapPin className="mt-1 size-4 shrink-0 text-copper" aria-hidden /> {contact?.office}
          </p>
        </div>
        <div>
          <p className="eyebrow text-white/45">Explore</p>
          <ul className="mt-4 space-y-3 text-sm text-white/80">
            <li><Link to="/about" className="hover:text-white">About Northgate</Link></li>
            <li><Link to="/markets" className="hover:text-white">All markets</Link></li>
            <li><Link to="/contact" className="hover:text-white">Talk to leasing</Link></li>
            <li><Link to="/?docs=with#results" className="hover:text-white">Properties with documents</Link></li>
            <li><Link to="/?sort=SIZE_DESC#results" className="hover:text-white">Largest buildings</Link></li>
            <li><Link to="/?sort=NEWEST#results" className="hover:text-white">Newest construction</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-6 text-xs leading-5 text-white/50 sm:px-6 md:flex-row md:justify-between lg:px-8">
          <p className="max-w-3xl">{site?.company.footer.notice}</p>
          <p className="shrink-0">
            © {new Date().getFullYear()} Northgate Industrial ·{' '}
            <a href={PHOTOS.CREDITS} className="underline-offset-2 hover:text-white hover:underline">Photo credits</a>
          </p>
        </div>
      </div>
    </footer>
  )
}

function Announcement() {
  const site = useSiteContent()
  const fill = useFill()
  const bar = site?.company.announcement
  if (!bar?.text) return null
  const text = fill(bar.text)
  return (
    <div data-edit="company.announcement" className="bg-night px-4 py-2 text-center text-sm text-white/90">
      {bar.link ? (
        bar.link.startsWith('/') ? (
          <Link to={bar.link} className="underline-offset-2 hover:underline">{text} →</Link>
        ) : (
          <a href={bar.link} target="_blank" rel="noreferrer" className="underline-offset-2 hover:underline">{text} →</a>
        )
      ) : (
        text
      )}
    </div>
  )
}

export function SiteLayout() {
  usePreviewEditing()
  return (
    <div className="flex min-h-full flex-col bg-canvas">
      <ScrollManager />
      {IS_PREVIEW && (
        <div className="bg-copper px-4 py-1.5 text-center text-xs font-semibold tracking-wide text-white">
          PREVIEW · unpublished changes from the website editor
        </div>
      )}
      <Announcement />
      <Header />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
