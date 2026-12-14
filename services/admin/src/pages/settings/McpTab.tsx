import { Bot, KeyRound, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'

import { formatRelative } from '@propdocs/shared/lib/format'
import { Button } from '@propdocs/shared/ui/Button'
import { Card } from '@propdocs/shared/ui/Card'
import { Input } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import { useCreateToken, useRevokeToken, useTokens } from '../../api/platform'
import { CopyField } from '../../components/platform/ConfigForm'

const API_URL = import.meta.env.VITE_API_PUBLIC_URL ?? 'http://localhost:8000'
const ENDPOINT = `${API_URL}/platform/mcp`

const TOOLS = [
  ['platform_health', 'Publication invariant, oldest review item, auto-match rate, counts by status'],
  ['search_properties', 'Find properties by address, city, ZIP, property code or parcel'],
  ['property_documents', 'Every document mapped to a property, its status and whether it is public'],
  ['review_queue', 'What is waiting for a person, oldest first, with the engine’s reason'],
  ['explain_document', 'Ranked candidates with evidence, plus the full audit trail of one document'],
]

export function McpTab() {
  const tokens = useTokens()
  const create = useCreateToken()
  const revoke = useRevokeToken()
  const toast = useToast()
  const [label, setLabel] = useState('')
  const [fresh, setFresh] = useState<string>()
  const token = fresh ?? '<your token>'
  const claudeCode = `claude mcp add --transport http propdocs ${ENDPOINT} --header "Authorization: Bearer ${token}"`
  const desktop = JSON.stringify(
    { mcpServers: { propdocs: { type: 'http', url: ENDPOINT, headers: { Authorization: `Bearer ${token}` } } } },
    null,
    2,
  )

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
      <div className="min-w-0 space-y-6">
        <Card className="rounded-2xl p-6">
          <div className="flex items-start gap-4">
            <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary">
              <Bot className="size-5" />
            </span>
            <div className="min-w-0 flex-1">
              <h3 className="font-medium text-ink">Platform MCP server</h3>
              <p className="mt-1 text-sm text-muted">
                Point Claude, an agent or any MCP client at PropDocs. Read-only by design: tools can look and explain, never
                approve or publish. Every token is revocable and its last use is recorded.
              </p>
              <div className="mt-4">
                <CopyField label="Endpoint (streamable HTTP)" value={ENDPOINT} />
              </div>
            </div>
          </div>
          <div className="mt-6 overflow-hidden rounded-xl shadow-card">
            <table className="w-full text-sm">
              <tbody className="divide-y divide-line">
                {TOOLS.map(([name, description]) => (
                  <tr key={name}>
                    <td className="w-56 bg-canvas px-4 py-2.5 font-mono text-xs text-ink">{name}</td>
                    <td className="px-4 py-2.5 text-ink-2">{description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="rounded-2xl p-6">
          <h3 className="font-medium text-ink">Connect a client</h3>
          <p className="mt-1 text-sm text-muted">{fresh ? 'Your new token is filled in below.' : 'Create a token, then copy one of these.'}</p>
          <div className="mt-4 space-y-4">
            <CopyField label="Claude Code" value={claudeCode} />
            <div>
              <p className="text-xs font-medium text-muted">Claude Desktop / any MCP client config</p>
              <pre className="mt-1 overflow-x-auto rounded-lg bg-night p-4 font-mono text-xs leading-5 text-white/85">{desktop}</pre>
            </div>
          </div>
        </Card>
      </div>

      <Card className="h-fit rounded-2xl">
        <div className="border-b border-line px-6 py-4">
          <h3 className="font-medium text-ink">Access tokens</h3>
          <p className="text-sm text-muted">Shown once at creation, stored only as a hash.</p>
        </div>
        <form
          className="flex gap-2 px-6 py-4"
          onSubmit={(event) => {
            event.preventDefault()
            if (!label.trim()) return
            create.mutate(label.trim(), {
              onSuccess: (result) => {
                setFresh(result.token)
                setLabel('')
                toast.push('ok', 'Token created', 'Copy it now: it will not be shown again.')
              },
              onError: (error) => toast.push('bad', 'Token not created', error.message),
            })
          }}
        >
          <Input className="min-w-0 flex-1" value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Label, e.g. Analytics team" aria-label="Token label" />
          <Button type="submit" variant="primary" icon={<Plus className="size-4" />} loading={create.isPending}>
            Create
          </Button>
        </form>
        {fresh && (
          <div className="mx-6 mb-4 rounded-xl bg-ok-soft p-3 ring-1 ring-ok/20">
            <CopyField label="New token (copy now)" value={fresh} />
          </div>
        )}
        <ul className="divide-y divide-line border-t border-line">
          {tokens.data?.length === 0 && <li className="px-6 py-6 text-sm text-muted">No tokens yet.</li>}
          {tokens.data?.map((t) => (
            <li key={t.id} className="flex items-center gap-3 px-6 py-3">
              <KeyRound className="size-4 text-subtle" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-ink">{t.label}</p>
                <p className="text-xs text-muted">
                  <span className="font-mono">{t.prefix}…</span> · by {t.created_by} · used {formatRelative(t.last_used_at)}
                </p>
              </div>
              <Button size="xs" variant="ghost" aria-label={`Revoke ${t.label}`} onClick={() => revoke.mutate(t.id)}>
                <Trash2 className="size-4" />
              </Button>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  )
}
