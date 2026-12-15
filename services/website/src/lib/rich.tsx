import { Fragment } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

// The editor's subset: **bold**, *italic* and [text](/path or https://…). Anything else is plain text, so editor
// content can never inject markup.
const TOKEN = /(\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)\s]+\))/g

function inline(text: string): ReactNode[] {
  return text.split(TOKEN).map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={i} className="font-semibold text-ink">{part.slice(2, -2)}</strong>
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) return <em key={i}>{part.slice(1, -1)}</em>
    const link = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(part)
    if (link) {
      const [, label, href] = link
      const cls = 'font-medium text-copper-dark underline-offset-2 hover:underline'
      if (href.startsWith('/')) return <Link key={i} to={href} className={cls}>{label}</Link>
      if (href.startsWith('https://')) return <a key={i} href={href} target="_blank" rel="noreferrer" className={cls}>{label}</a>
      return <Fragment key={i}>{label}</Fragment>
    }
    return <Fragment key={i}>{part}</Fragment>
  })
}

/** Paragraphs separated by an empty line, each with the inline subset above. */
export function RichText({ text, className }: { text: string; className?: string }) {
  return (
    <div className={className}>
      {text.split(/\n\s*\n/).filter(Boolean).map((paragraph, i) => (
        <p key={i} className={i ? 'mt-4' : undefined}>{inline(paragraph.trim())}</p>
      ))}
    </div>
  )
}
