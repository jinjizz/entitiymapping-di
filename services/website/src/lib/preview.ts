import { useEffect } from 'react'

import { ADMIN_ORIGINS, IS_PREVIEW } from '../api/site'

/**
 * Inside the console's editor, the site is shown in a frame with ?preview=1. There:
 * - parts marked data-edit="<page>.<section>" are outlined, and a click opens that section in the editor;
 * - text marked with ``editable(field, raw)`` can be typed over in place. While editing, the element shows the raw
 *   text (with {placeholders}, not the filled-in numbers); Enter or leaving the field sends it to the editor's draft,
 *   Esc puts it back. Nothing is saved here: the editor owns the draft and publishing.
 * - pointing at a part outlines it and shows its name (the editor sends the names); the part being edited in the
 *   console keeps a solid frame and is scrolled into view when it is picked there;
 * - links and forms do nothing, so the editor never navigates away by accident.
 * Outside the editor all of this is off and ``editable`` adds nothing to the page.
 */
const SEND = (message: object) => window.parent.postMessage(message, '*')

/** Attributes that make a text element editable in the preview; an empty object on the public site. */
export function editable(field: string, raw: string | undefined): Record<string, string> {
  return IS_PREVIEW ? { 'data-field': field, 'data-raw': raw ?? '' } : {}
}

function beginEditing(el: HTMLElement, section: string) {
  if (el.isContentEditable) return
  const shown = el.innerHTML
  el.textContent = el.dataset.raw ?? el.textContent ?? ''
  el.contentEditable = 'plaintext-only'
  el.classList.add('pdr-editing')
  el.focus()
  document.getSelection()?.selectAllChildren(el)

  const finish = (keep: boolean) => {
    el.removeEventListener('blur', onBlur)
    el.removeEventListener('keydown', onKey)
    el.contentEditable = 'false'
    el.classList.remove('pdr-editing')
    const value = (el.textContent ?? '').trim()
    // The editor re-renders the page from its draft; until then show what was there or what was typed.
    if (keep && value !== (el.dataset.raw ?? '')) {
      SEND({ type: 'pdr-site-field', target: section, field: el.dataset.field, value })
    } else {
      el.innerHTML = shown
    }
  }
  const onBlur = () => finish(true)
  const onKey = (event: KeyboardEvent) => {
    if (event.key === 'Escape') { event.preventDefault(); finish(false) }
    if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); el.blur() }
  }
  el.addEventListener('blur', onBlur)
  el.addEventListener('keydown', onKey)
}

let labels: Record<string, string> = {}

/** The floating name tag shown at the top-left corner of the part under the pointer. */
function nameTag(): HTMLElement {
  let tag = document.getElementById('pdr-name-tag')
  if (!tag) {
    tag = document.createElement('div')
    tag.id = 'pdr-name-tag'
    tag.hidden = true
    document.body.appendChild(tag)
  }
  return tag
}

function select(target: string | null, scroll: boolean) {
  document.querySelectorAll('.pdr-selected').forEach((el) => el.classList.remove('pdr-selected'))
  if (!target) return
  const parts = document.querySelectorAll<HTMLElement>(`[data-edit="${CSS.escape(target)}"]`)
  parts.forEach((el) => el.classList.add('pdr-selected'))
  if (scroll) parts[0]?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

export function usePreviewEditing() {
  useEffect(() => {
    if (!IS_PREVIEW) return
    document.documentElement.classList.add('pdr-preview')
    const tag = nameTag()
    let hovered: HTMLElement | null = null
    const onOver = (event: MouseEvent) => {
      const part = (event.target as HTMLElement).closest<HTMLElement>('[data-edit]')
      if (part === hovered) return
      hovered?.classList.remove('pdr-hover')
      hovered = part
      if (!part) { tag.hidden = true; return }
      part.classList.add('pdr-hover')
      const box = part.getBoundingClientRect()
      tag.textContent = labels[part.dataset.edit ?? ''] ?? 'Edit this part'
      tag.style.left = `${Math.max(box.left, 0)}px`
      tag.style.top = `${Math.max(box.top, 0)}px`
      tag.hidden = false
    }
    const onLeave = () => { hovered?.classList.remove('pdr-hover'); hovered = null; tag.hidden = true }
    const onScroll = () => { tag.hidden = true }
    // The console tells the page what each part is called and which one it is editing.
    const onMessage = (event: MessageEvent) => {
      if (!ADMIN_ORIGINS.has(event.origin) || event.data?.type !== 'pdr-site-ui') return
      labels = event.data.labels ?? labels
      select(event.data.selected ?? null, Boolean(event.data.scroll))
    }
    const onClick = (event: MouseEvent) => {
      const target = event.target as HTMLElement
      const marked = target.closest<HTMLElement>('[data-edit]')
      const field = target.closest<HTMLElement>('[data-field]')
      if (field?.isContentEditable) return // clicks inside the text being edited move the caret
      if (target.closest('a, button, form') || marked) event.preventDefault()
      if (!marked) return
      select(marked.dataset.edit ?? null, false)
      SEND({ type: 'pdr-site-edit', target: marked.dataset.edit })
      if (field && marked.contains(field)) beginEditing(field, marked.dataset.edit ?? '')
    }
    const onSubmit = (event: Event) => event.preventDefault()
    document.addEventListener('click', onClick, true)
    document.addEventListener('submit', onSubmit, true)
    document.addEventListener('mouseover', onOver)
    document.documentElement.addEventListener('mouseleave', onLeave)
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('message', onMessage)
    SEND({ type: 'pdr-site-ui-ready' })
    return () => {
      document.removeEventListener('click', onClick, true)
      document.removeEventListener('submit', onSubmit, true)
      document.removeEventListener('mouseover', onOver)
      document.documentElement.removeEventListener('mouseleave', onLeave)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('message', onMessage)
    }
  }, [])
}
