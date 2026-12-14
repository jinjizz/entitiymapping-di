import { createContext, useContext, useMemo } from 'react'
import type { ReactNode } from 'react'
import { Toaster, toast } from 'sonner'

/* Toasts are sonner: stacked, swipeable, announced to screen readers. The app keeps its own
 * small API (``useToast().push``) so call sites never import the library directly. */

type ToastTone = 'ok' | 'bad' | 'info'

interface ToastApi {
  push: (tone: ToastTone, title: string, description?: string) => void
}

const ToastContext = createContext<ToastApi | null>(null)
const SHOW = { ok: toast.success, bad: toast.error, info: toast.info }

export function ToastProvider({ children }: { children: ReactNode }) {
  const api = useMemo<ToastApi>(
    () => ({ push: (tone, title, description) => SHOW[tone](title, description ? { description } : undefined) }),
    [],
  )
  return (
    <ToastContext.Provider value={api}>
      {children}
      <Toaster
        position="bottom-right"
        visibleToasts={4}
        toastOptions={{
          classNames: {
            toast: '!rounded-xl !bg-surface !text-ink !shadow-pop !border-0 !font-sans',
            description: '!text-muted',
            success: '[&_[data-icon]]:!text-ok',
            error: '[&_[data-icon]]:!text-bad',
            info: '[&_[data-icon]]:!text-primary',
          },
        }}
      />
    </ToastContext.Provider>
  )
}

export function useToast(): ToastApi {
  const api = useContext(ToastContext)
  if (!api) throw new Error('useToast must be used inside <ToastProvider>')
  return api
}
