import { ArrowLeft, Cloud, FolderTree, HardDrive, Plug, X } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@propdocs/shared/ui/Button'
import { Input } from '@propdocs/shared/ui/Form'
import { useToast } from '@propdocs/shared/ui/Toast'

import type { CatalogEntry } from '../../api/platform'
import { useCatalog, useCreateConnection } from '../../api/platform'
import { ConfigFields } from '../../components/platform/ConfigForm'
import { McpMapping } from './McpMapping'

export const KIND_ICON: Record<string, typeof Cloud> = {
  SHAREPOINT: Cloud,
  GOOGLE_DRIVE: FolderTree,
  MCP_REMOTE: Plug,
  LOCAL_FOLDER: HardDrive,
}

export function AddConnector({ onClose, onCreated }: { onClose: () => void; onCreated: (id: number) => void }) {
  const catalog = useCatalog()
  const create = useCreateConnection()
  const toast = useToast()
  const [entry, setEntry] = useState<CatalogEntry>()
  const [name, setName] = useState('')
  const [config, setConfig] = useState<Record<string, string>>({})
  const [secret, setSecret] = useState('')

  return (
    <div className="fixed inset-0 z-50 flex animate-fade-in items-center justify-center bg-ink/20 p-4 backdrop-blur-[2px]" role="dialog" aria-modal>
      <div className="max-h-[90vh] w-full max-w-3xl animate-slide-in overflow-y-auto rounded-2xl bg-surface shadow-pop">
        <div className="sticky top-0 z-10 flex items-center justify-between bg-surface/90 px-6 py-4 shadow-[inset_0_-1px_0_var(--color-line)] backdrop-blur">
          <div className="flex items-center gap-2">
            {entry && (
              <button type="button" onClick={() => setEntry(undefined)} className="pressable rounded-full p-1.5 text-muted hover:bg-hover" aria-label="Back">
                <ArrowLeft className="size-4" />
              </button>
            )}
            <h2 className="text-[15px] font-medium tracking-[-0.01em] text-ink">{entry ? `Connect ${entry.name}` : 'Add a connector'}</h2>
          </div>
          <button type="button" onClick={onClose} className="pressable rounded-full p-1.5 text-muted hover:bg-hover" aria-label="Close">
            <X className="size-5" />
          </button>
        </div>

        {!entry ? (
          <div className="grid gap-3 p-6 sm:grid-cols-2">
            {catalog.data?.map((item) => {
              const Icon = KIND_ICON[item.kind] ?? Plug
              return (
                <button
                  key={item.kind}
                  type="button"
                  onClick={() => setEntry(item)}
                  className="group pressable cursor-pointer rounded-2xl bg-surface p-5 text-left shadow-card hover:shadow-raise-active [&:active]:scale-[0.98]"
                >
                  <span className="flex size-10 items-center justify-center rounded-xl bg-surface text-primary shadow-bevel">
                    <Icon className="size-5" />
                  </span>
                  <p className="mt-4 text-[15px] font-medium tracking-[-0.01em] text-ink">{item.name}</p>
                  <p className="text-xs text-subtle">{item.vendor}</p>
                  <p className="mt-2 text-sm leading-6 text-muted">{item.summary}</p>
                </button>
              )
            })}
          </div>
        ) : (
          <form
            className="space-y-5 p-6"
            onSubmit={(event) => {
              event.preventDefault()
              create.mutate(
                { name, kind: entry.kind, config, secret: secret || null },
                {
                  onSuccess: (row) => {
                    toast.push('ok', `${row.name} saved`, 'Next: run the connection test, then switch it on.')
                    onCreated(row.id as number)
                  },
                  onError: (error) => toast.push('bad', 'Not saved', error.message),
                },
              )
            }}
          >
            <label className="block">
              <span className="text-[13px] font-medium text-ink">Name</span>
              <Input className="mt-1.5" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Leasing SharePoint" required />
              <span className="mt-1 block text-xs text-muted">Shown on documents and in the audit trail.</span>
            </label>
            <ConfigFields
              fields={entry.fields}
              values={config}
              secret={secret}
              onChange={(key, value) => setConfig((c) => ({ ...c, [key]: value }))}
              onSecret={setSecret}
            />
            {entry.fields.some((f) => f.widget === 'mcp_mapping') && (
              <McpMapping
                url={config.url ?? ''}
                token={secret}
                value={config.mapping ?? ''}
                onChange={(json) => setConfig((c) => ({ ...c, mapping: json }))}
              />
            )}
            <p className="rounded-xl bg-canvas px-4 py-3 text-xs leading-5 text-muted shadow-[inset_0_0_0_1px_var(--color-line)]">
              <span className="font-medium text-ink-2">Permissions: </span>
              {entry.permissions} Credentials are encrypted on arrival; only the connectors service can read them.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <Button onClick={onClose}>Cancel</Button>
              <Button type="submit" variant="primary" loading={create.isPending}>
                Save connector
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
