import { useEffect } from 'react'

import { IS_PREVIEW } from '../api/site'

/**
 * Inside the console's editor, the site is shown in a frame with ?preview=1. There, parts marked with
 * data-edit="<page>.<section>" are outlined, a click opens that section in the editor, and links do nothing,
 * so the editor never navigates away by accident. Outside the editor this does nothing.
 */
export function usePreviewEditing() {
  useEffect(() => {
    if (!IS_PREVIEW) return
    document.documentElement.classList.add('pdr-preview')
    const onClick = (event: MouseEvent) => {
      const target = event.target as HTMLElement
      const marked = target.closest<HTMLElement>('[data-edit]')
      if (target.closest('a, button, form') || marked) event.preventDefault()
      if (marked) window.parent.postMessage({ type: 'pdr-site-edit', target: marked.dataset.edit }, '*')
    }
    const onSubmit = (event: Event) => event.preventDefault()
    document.addEventListener('click', onClick, true)
    document.addEventListener('submit', onSubmit, true)
    return () => {
      document.removeEventListener('click', onClick, true)
      document.removeEventListener('submit', onSubmit, true)
    }
  }, [])
}
