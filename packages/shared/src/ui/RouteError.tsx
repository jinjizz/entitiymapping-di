import { useRouteError } from 'react-router-dom'

import { ErrorState } from './Feedback'

/** Route-level fallback: a readable message with a reload, never a raw stack trace. */
export function RouteError() {
  const error = useRouteError()
  if (import.meta.env.DEV) console.error(error)
  return (
    <div className="mx-auto max-w-3xl px-4 py-16">
      <ErrorState error={error} onRetry={() => window.location.reload()} />
    </div>
  )
}
