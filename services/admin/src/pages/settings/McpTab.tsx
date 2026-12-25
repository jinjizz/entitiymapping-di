import { Bot } from 'lucide-react'
import { useState } from 'react'

import { Card } from '@propdocs/shared/ui/Card'

import { CopyField } from '../../components/platform/ConfigForm'
import { apiUrl } from '../../lib/links'
import { TokensCard } from './TokensCard'

const endpoint = () => `${apiUrl()}/platform/mcp`

const TOOLS = [
  ['platform_health', 'Publication invariant, oldest review item, auto-match rate, counts by status'],
  ['search_properties', 'Find properties by address, city, ZIP, property code or parcel'],
  ['property_documents', 'Every document mapped to a property, its status and whether it is public'],
  ['review_queue', 'What is waiting for a person, oldest first, with the engine’s reason'],
  ['explain_document', 'Ranked candidates with evidence, plus the full audit trail of one document'],
]

export function McpTab() {
  const [fresh, setFresh] = useState<string>()
  const token = fresh ?? '<your token>'
  const claudeCode = `claude mcp add --transport http propdocs ${endpoint()} --header "Authorization: Bearer ${token}"`
  const desktop = JSON.stringify(
    { mcpServers: { propdocs: { type: 'http', url: endpoint(), headers: { Authorization: `Bearer ${token}` } } } },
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
                approve or publish. Every token ends by itself, can be cancelled, and shows when it was last used.
              </p>
              <div className="mt-4">
                <CopyField label="Endpoint (streamable HTTP)" value={endpoint()} />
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

      <TokensCard scope="MCP" title="Access tokens" hint="One for each tool or team. Shown once, stored only as a hash." placeholder="For example Analytics team"
        fresh={fresh} onFresh={setFresh} />
    </div>
  )
}
