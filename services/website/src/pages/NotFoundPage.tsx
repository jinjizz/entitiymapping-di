import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return (
    <div className="mx-auto flex max-w-xl flex-col items-center px-4 py-24 text-center">
      <p className="eyebrow text-copper">404</p>
      <h1 className="mt-3 font-display text-3xl font-semibold text-ink">This property is not available</h1>
      <p className="mt-3 text-muted">It may have been leased or removed from the portfolio.</p>
      <Link to="/" className="mt-8 rounded-lg bg-night px-4 py-2.5 text-sm font-medium text-white hover:bg-night-3">
        Browse all properties
      </Link>
    </div>
  )
}
