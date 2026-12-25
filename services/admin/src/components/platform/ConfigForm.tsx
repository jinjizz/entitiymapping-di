import { CircleAlert, CircleCheck, Copy, KeyRound, TriangleAlert } from 'lucide-react'
import { useState } from 'react'

import { cx, formatRelative } from '@propdocs/shared/lib/format'
import { Input } from '@propdocs/shared/ui/Form'

import type { Check, FieldDef, TestResult } from '../../api/platform'

const ICON = { OK: CircleCheck, WARN: TriangleAlert, FAIL: CircleAlert }
const TONE = { OK: 'text-ok', WARN: 'text-warn', FAIL: 'text-bad' }

export function CheckList({ result, className }: { result: TestResult | null | undefined; className?: string }) {
  if (!result) return null
  return (
    <div className={cx('rounded-xl p-4 ring-1', result.ok ? 'bg-ok-soft/60 ring-ok/20' : 'bg-bad-soft/60 ring-bad/20', className)}>
      <div className="flex items-center justify-between gap-3">
        <p className={cx('text-sm font-medium', result.ok ? 'text-ok' : 'text-bad')}>
          {result.ok ? 'Connection test passed' : 'Connection test failed'}
        </p>
        {result.at && <p className="text-xs text-muted">{formatRelative(result.at)}</p>}
      </div>
      <ul className="mt-3 space-y-2">
        {result.checks.map((check: Check, i) => {
          const Icon = ICON[check.status]
          return (
            <li key={`${check.id}-${i}`} className="flex items-start gap-2 text-sm text-ink-2">
              <Icon className={cx('mt-0.5 size-4 shrink-0', TONE[check.status])} aria-hidden />
              <span className="break-words">{check.message}</span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function CopyField({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <div>
      <p className="text-xs font-medium text-muted">{label}</p>
      <div className="mt-1 flex items-center gap-2 rounded-lg bg-canvas px-3 py-2 shadow-card">
        <code className="min-w-0 flex-1 truncate font-mono text-xs text-ink">{value}</code>
        <button
          type="button"
          onClick={() => {
            void navigator.clipboard.writeText(value)
            setCopied(true)
            window.setTimeout(() => setCopied(false), 1500)
          }}
          className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:text-primary-dark"
        >
          <Copy className="size-3.5" aria-hidden /> {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
    </div>
  )
}

interface FieldsProps {
  fields: FieldDef[]
  values: Record<string, string>
  secret: string
  secretHint?: string
  onChange: (key: string, value: string) => void
  onSecret: (value: string) => void
}

/** A form generated from a server-side field list: the server owns what is asked for; secrets are write-only. */
export function ConfigFields({ fields, values, secret, secretHint, onChange, onSecret }: FieldsProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {fields.filter((field) => !field.widget).map((field) => {
        const id = `cfg-${field.key}`
        const wide = field.multiline || field.key.includes('url')
        return (
          <label key={field.key} htmlFor={id} className={cx('block', wide && 'sm:col-span-2')}>
            <span className="flex items-center gap-1.5 text-sm font-medium text-ink">
              {field.secret && <KeyRound className="size-3.5 text-copper" aria-hidden />}
              {field.label}
              {field.optional && <span className="font-normal text-subtle">optional</span>}
            </span>
            {field.multiline ? (
              <textarea
                id={id}
                value={field.secret ? secret : (values[field.key] ?? '')}
                onChange={(e) => (field.secret ? onSecret(e.target.value) : onChange(field.key, e.target.value))}
                rows={4}
                placeholder={field.secret && secretHint ? `Stored (${secretHint}). Paste a new key to replace it.` : field.placeholder}
                className="mt-1.5 w-full rounded-lg bg-surface px-3 py-2 font-mono text-xs text-ink shadow-[inset_0_0_0_1px_var(--color-line)] outline-none focus:shadow-[inset_0_0_0_1px_var(--color-primary),0_0_0_3px_color-mix(in_srgb,var(--color-primary)_14%,transparent)]"
                autoComplete="off"
                spellCheck={false}
              />
            ) : (
              <Input
                id={id}
                className="mt-1.5"
                type={field.secret ? 'password' : 'text'}
                autoComplete={field.secret ? 'new-password' : 'off'}
                value={field.secret ? secret : (values[field.key] ?? '')}
                placeholder={field.secret && secretHint ? `Stored ${secretHint} · type to replace` : field.placeholder}
                onChange={(e) => (field.secret ? onSecret(e.target.value) : onChange(field.key, e.target.value))}
              />
            )}
            {field.help && <span className="mt-1 block text-xs text-muted">{field.help}</span>}
          </label>
        )
      })}
    </div>
  )
}
