import { ArrowRight, CircleCheck, Eye, Radar, Wrench } from 'lucide-react'
import { useState } from 'react'

import { cx } from '@propdocs/shared/lib/format'
import { Badge } from '@propdocs/shared/ui/Badge'
import { Button } from '@propdocs/shared/ui/Button'
import { Input, Select } from '@propdocs/shared/ui/Form'

import type { Discovery, ToolMapping } from '../../api/platform'
import { useDiscoverServer } from '../../api/platform'

/* "Any MCP server": discover what the server offers, then map its tools onto the source contract.
 *
 * A server that already offers list_files / fetch_file needs nothing. For any other (an official vendor server)
 * the suggestion from the connectors service is pre-filled and editable; the connection test is what proves it.
 * The mapping is stored as JSON in the connection's `mapping` setting. */

const FIELD_LABELS: [keyof ToolMapping['fields'], string, string][] = [
  ['rel_path', 'Path', 'Required. Where each file’s path or id is'],
  ['size_bytes', 'Size', 'Bytes; empty to measure on read'],
  ['modified_at', 'Modified', 'ISO time or epoch seconds'],
  ['sha256', 'sha256', 'Empty: hashed on read'],
]

function firstEntry(args: Record<string, string>): [string, string] {
  return Object.entries(args)[0] ?? ['', '']
}

function Labeled({ label, hint, children, className }: { label: string; hint?: string; children: React.ReactNode; className?: string }) {
  return (
    <label className={cx('block', className)}>
      <span className="text-[13px] font-medium text-ink">{label}</span>
      <div className="mt-1.5">{children}</div>
      {hint && <span className="mt-1 block text-[11px] text-subtle">{hint}</span>}
    </label>
  )
}

function MappingEditor({ mapping, tools, onChange }: { mapping: ToolMapping; tools: string[]; onChange: (m: ToolMapping) => void }) {
  const [listArg, listValue] = firstEntry(mapping.list_args)
  const [fetchArg, fetchValue] = firstEntry(mapping.fetch_args)
  const set = (patch: Partial<ToolMapping>) => onChange({ ...mapping, ...patch })
  const tool = (value: string, key: 'list_tool' | 'fetch_tool') => (
    <Select value={value} onChange={(e) => set({ [key]: e.target.value })}>
      <option value="">Choose a tool…</option>
      {tools.map((name) => <option key={name} value={name}>{name}</option>)}
    </Select>
  )
  return (
    <div className="space-y-4 rounded-xl bg-canvas p-4 shadow-[inset_0_0_0_1px_var(--color-line)]">
      <p className="flex items-center gap-2 text-[13px] font-medium text-ink"><Wrench className="size-4 text-subtle" /> Map its tools onto PropDocs</p>
      <div className="grid gap-3 sm:grid-cols-[1fr_auto_1fr] sm:items-end">
        <Labeled label="Lists files with">{tool(mapping.list_tool, 'list_tool')}</Labeled>
        <ArrowRight className="mb-2.5 hidden size-4 text-subtle sm:block" />
        <Labeled label="Reads a file with">{tool(mapping.fetch_tool, 'fetch_tool')}</Labeled>
      </div>
      <div className="grid gap-3 sm:grid-cols-4">
        <Labeled label="List argument" hint="Gets the source name">
          <Input value={listArg} placeholder="folder" onChange={(e) => set({ list_args: e.target.value ? { [e.target.value]: listValue || '{source}' } : {} })} />
        </Labeled>
        <Labeled label="Files are at" hint="Key in its result">
          <Input value={mapping.files_key} placeholder="files" onChange={(e) => set({ files_key: e.target.value })} />
        </Labeled>
        <Labeled label="Read argument" hint="Gets the file path">
          <Input value={fetchArg} placeholder="id" onChange={(e) => set({ fetch_args: e.target.value ? { [e.target.value]: fetchValue || '{path}' } : {} })} />
        </Labeled>
        <Labeled label="Base64 content at" hint="Dotted key, e.g. data.b64">
          <Input value={mapping.content_key} placeholder="content_base64" onChange={(e) => set({ content_key: e.target.value })} />
        </Labeled>
      </div>
      <div className="grid gap-3 sm:grid-cols-4">
        {FIELD_LABELS.map(([key, label, hint]) => (
          <Labeled key={key} label={`${label} field`} hint={hint}>
            <Input value={mapping.fields[key]} onChange={(e) => set({ fields: { ...mapping.fields, [key]: e.target.value } })} />
          </Labeled>
        ))}
      </div>
    </div>
  )
}

export function McpMapping({ url, token, value, onChange }: { url: string; token: string; value: string; onChange: (json: string) => void }) {
  const discover = useDiscoverServer()
  const [found, setFound] = useState<Discovery>()
  const mapping: ToolMapping | null = value ? JSON.parse(value) : found?.suggested_mapping ?? null

  const run = () =>
    discover.mutate({ url, token }, {
      onSuccess: (report) => {
        setFound(report)
        onChange(report.speaks_contract || !report.suggested_mapping ? '' : JSON.stringify(report.suggested_mapping))
      },
    })

  return (
    <div className="space-y-4 sm:col-span-2">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-surface p-4 shadow-card">
        <div>
          <p className="text-[13px] font-medium text-ink">Discover what this server offers</p>
          <p className="mt-0.5 text-xs text-muted">Lists its tools. The URL is checked by the connectors service’s outbound guard first.</p>
        </div>
        <Button size="sm" icon={<Radar className="size-4" />} loading={discover.isPending} disabled={!url} onClick={run}>
          Discover tools
        </Button>
      </div>
      {discover.isError && (
        <p className="rounded-xl bg-bad-soft px-4 py-3 text-sm text-bad shadow-[inset_0_0_0_1px_rgb(217_45_32/0.18)]">{discover.error.message}</p>
      )}
      {found && (
        <div className="animate-slide-in space-y-4">
          <div className="flex flex-wrap gap-2">
            {found.tools.map((t) => (
              <span key={t.name} title={t.description} className="inline-flex h-7 items-center gap-1.5 rounded-full bg-surface px-3 font-mono text-xs text-ink-2 shadow-bevel">
                {t.read_only && <Eye className="size-3 text-ok" aria-label="read-only" />}
                {t.name}
              </span>
            ))}
          </div>
          {found.speaks_contract ? (
            <p className="flex items-center gap-2 rounded-xl bg-ok-soft px-4 py-3 text-sm text-[#15803d] shadow-[inset_0_0_0_1px_rgb(22_163_74/0.2)]">
              <CircleCheck className="size-4" /> Speaks the PropDocs contract (list_files, fetch_file). No mapping needed.
            </p>
          ) : (
            <>
              <Badge tone="info">Suggested mapping · check it, then run the connection test</Badge>
              {mapping && (
                <MappingEditor mapping={mapping} tools={found.tools.map((t) => t.name)} onChange={(m) => onChange(JSON.stringify(m))} />
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}
