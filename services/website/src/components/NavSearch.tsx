import { useEffect, useState, type FormEvent } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'

import { cx } from '@propdocs/shared/lib/format'
import { SearchInput } from '@propdocs/shared/ui/Form'

/**
 * The header search. It searches on submit (not per keystroke) so it never fights the hero search's debounce,
 * and it works from any page: it sends the visitor to the home results with the query in the URL.
 */
export function NavSearch({ className, onSearch }: { className?: string; onSearch?: () => void }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [search] = useSearchParams()
  const current = pathname === '/' ? (search.get('q') ?? '') : ''
  const [draft, setDraft] = useState(current)

  useEffect(() => {
    setDraft(current)
  }, [current])

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const query = draft.trim()
    navigate(query ? `/?q=${encodeURIComponent(query)}#results` : '/#results')
    // ScrollManager only reacts to a hash change; a second search from the home page needs its own scroll.
    window.requestAnimationFrame(() => document.getElementById('results')?.scrollIntoView({ behavior: 'smooth' }))
    onSearch?.()
  }

  return (
    <form role="search" onSubmit={submit} className={cx('min-w-0', className)}>
      <SearchInput
        value={draft}
        onChange={setDraft}
        placeholder="Search by address, city or code"
        aria-label="Search properties"
        className="[&_input]:rounded-full [&_input]:bg-canvas"
      />
    </form>
  )
}
