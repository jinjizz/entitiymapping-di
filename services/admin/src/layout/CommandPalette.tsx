import { Command } from 'cmdk'
import { Cable, CornerDownLeft, KeyRound, Play, Plug, ShieldCheck } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useToast } from '@propdocs/shared/ui/Toast'

import { useStartJob } from '../api/hooks'
import { useMe } from '../api/platform'
import { visibleSections } from './navigation'

/* Ctrl/⌘ K: jump anywhere, run the common actions (cmdk). Opened from the keyboard or from
 * the sidebar's search button through a window event, so nothing has to thread state through the tree. */

const OPEN_EVENT = 'pdr:command-palette'

export function openCommandPalette() {
  window.dispatchEvent(new Event(OPEN_EVENT))
}

interface Action {
  label: string
  icon: LucideIcon
  keywords: string
  run: () => void
}

function Row({ icon: Icon, label, onSelect, keywords }: { icon: LucideIcon; label: string; onSelect: () => void; keywords?: string }) {
  return (
    <Command.Item
      value={label}
      keywords={keywords ? keywords.split(' ') : undefined}
      onSelect={onSelect}
      className="flex h-9 cursor-pointer items-center gap-2.5 rounded-lg px-2.5 text-sm text-ink-2 data-[selected=true]:bg-[#f3f5f9] data-[selected=true]:text-ink"
    >
      <Icon className="size-4 text-subtle" aria-hidden />
      <span className="flex-1">{label}</span>
    </Command.Item>
  )
}

export function CommandPalette() {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const startJob = useStartJob()
  const toast = useToast()
  const sections = visibleSections(useMe().data)

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === 'k' && (event.metaKey || event.ctrlKey)) {
        event.preventDefault()
        setOpen((value) => !value)
      }
    }
    const onOpen = () => setOpen(true)
    window.addEventListener('keydown', onKey)
    window.addEventListener(OPEN_EVENT, onOpen)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener(OPEN_EVENT, onOpen)
    }
  }, [])

  const go = (to: string) => {
    setOpen(false)
    navigate(to)
  }
  const actions: Action[] = [
    {
      label: 'Run pipeline now', icon: Play, keywords: 'sync ingest resolve job',
      run: () => startJob.mutate('PIPELINE', {
        onSuccess: (job) => toast.push('info', `Pipeline job #${job.id} queued`),
        onError: (error) => toast.push('bad', 'Could not start pipeline', error.message),
      }),
    },
    { label: 'Add a connector', icon: Plug, keywords: 'sharepoint drive mcp box s3 new', run: () => navigate('/connectors?add=1') },
    { label: 'Connect an MCP client', icon: KeyRound, keywords: 'token claude agent', run: () => navigate('/settings?tab=mcp') },
    { label: 'Configure single sign-on', icon: ShieldCheck, keywords: 'sso entra google', run: () => navigate('/settings') },
    { label: 'Open MCP call log', icon: Cable, keywords: 'connectors logs calls', run: () => navigate('/connectors') },
  ]

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-ink/20 p-4 pt-[14vh] animate-fade-in" onMouseDown={() => setOpen(false)}>
      <Command
        label="Command palette"
        loop
        onMouseDown={(event) => event.stopPropagation()}
        onKeyDown={(event) => event.key === 'Escape' && setOpen(false)}
        className="w-full max-w-xl animate-slide-in overflow-hidden rounded-2xl bg-surface shadow-pop"
      >
        <Command.Input
          autoFocus
          placeholder="Search pages and actions…"
          className="h-12 w-full bg-transparent px-4 text-[15px] text-ink shadow-[inset_0_-1px_0_var(--color-line)] outline-none placeholder:text-subtle"
        />
        <Command.List className="max-h-[50vh] overflow-y-auto p-2">
          <Command.Empty className="px-3 py-8 text-center text-sm text-muted">Nothing matches.</Command.Empty>
          <Command.Group heading="Actions" className="[&_[cmdk-group-heading]]:eyebrow [&_[cmdk-group-heading]]:px-2.5 [&_[cmdk-group-heading]]:py-2 [&_[cmdk-group-heading]]:text-subtle">
            {actions.map((action) => (
              <Row key={action.label} icon={action.icon} label={action.label} keywords={action.keywords}
                   onSelect={() => { setOpen(false); action.run() }} />
            ))}
          </Command.Group>
          {sections.map((section) => (
            <Command.Group key={section.title} heading={section.title}
                           className="[&_[cmdk-group-heading]]:eyebrow [&_[cmdk-group-heading]]:px-2.5 [&_[cmdk-group-heading]]:pt-3 [&_[cmdk-group-heading]]:pb-2 [&_[cmdk-group-heading]]:text-subtle">
              {section.items.map((item) => (
                <Row key={item.to} icon={item.icon} label={item.label} keywords={item.keywords} onSelect={() => go(item.to)} />
              ))}
            </Command.Group>
          ))}
        </Command.List>
        <div className="flex items-center justify-end gap-3 px-4 py-2.5 text-[11px] text-subtle shadow-[inset_0_1px_0_var(--color-line)]">
          <span className="flex items-center gap-1"><CornerDownLeft className="size-3" /> open</span>
          <span>Esc close</span>
        </div>
      </Command>
    </div>
  )
}
