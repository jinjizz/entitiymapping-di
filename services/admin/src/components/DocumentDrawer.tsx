import { X } from 'lucide-react'
import { useEffect } from 'react'

import { ErrorState, Spinner } from '@propdocs/shared/ui/Feedback'
import { IconButton } from '@propdocs/shared/ui/Button'

import { useDocument } from '../api/hooks'
import { DecisionPanel } from './DecisionPanel'
import { PdfViewer } from './PdfViewer'

/** Full-height overlay: the PDF on the left, the decision panel on the right. Esc closes. */
export function DocumentDrawer({ id, onClose }: { id: number; onClose: () => void }) {
  const query = useDocument(id)
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-modal="true" aria-label={`Document ${id}`}>
      <button type="button" className="absolute inset-0 animate-fade-in bg-night/40" onClick={onClose} aria-label="Close" />
      <div className="relative flex h-full w-full max-w-[1200px] animate-slide-in bg-surface shadow-pop">
        <IconButton label="Close (Esc)" onClick={onClose} className="absolute top-2 right-2 z-10 bg-surface">
          <X className="size-4" />
        </IconButton>
        {query.isError ? (
          <div className="m-auto w-96"><ErrorState error={query.error} onRetry={() => query.refetch()} /></div>
        ) : !query.data ? (
          <Spinner className="m-auto" />
        ) : (
          <>
            <div className="hidden min-w-0 flex-1 md:block"><PdfViewer detail={query.data} /></div>
            <div className="w-full shrink-0 border-l border-line md:w-[420px]"><DecisionPanel detail={query.data} /></div>
          </>
        )}
      </div>
    </div>
  )
}
