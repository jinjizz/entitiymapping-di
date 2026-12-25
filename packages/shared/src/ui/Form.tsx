import { Search, X } from 'lucide-react'
import type { InputHTMLAttributes, ReactNode, Ref, SelectHTMLAttributes } from 'react'

import { cx } from '../lib/format'

const FIELD =
  'h-9 w-full rounded-lg bg-surface px-3 text-sm text-ink shadow-[inset_0_0_0_1px_var(--color-line),0_1px_2px_rgb(10_16_36/0.04)] ' +
  'transition-shadow duration-150 placeholder:text-subtle hover:shadow-[inset_0_0_0_1px_var(--color-line-strong)] ' +
  'focus:shadow-[inset_0_0_0_1px_var(--color-primary),0_0_0_3px_color-mix(in_srgb,var(--color-primary)_14%,transparent)] ' +
  'focus:outline-none disabled:bg-canvas'

export function Input({ className, ...rest }: InputHTMLAttributes<HTMLInputElement> & { ref?: Ref<HTMLInputElement> }) {
  return <input {...rest} className={cx(FIELD, className)} />
}

export function Select({
  className, children, ...rest
}: SelectHTMLAttributes<HTMLSelectElement> & { children: ReactNode }) {
  return (
    <select {...rest} className={cx(FIELD, 'cursor-pointer pr-8', className)}>
      {children}
    </select>
  )
}

interface SearchInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'onChange' | 'size'> {
  value: string
  onChange: (value: string) => void
  size?: 'md' | 'lg'
  shortcut?: string
}

export function SearchInput({ value, onChange, size = 'md', shortcut, className, ...rest }: SearchInputProps) {
  const large = size === 'lg'
  return (
    <div className={cx('relative', className)}>
      <Search
        className={cx('pointer-events-none absolute top-1/2 -translate-y-1/2 text-subtle', large ? 'left-4 size-5' : 'left-3 size-4')}
        aria-hidden
      />
      <input
        type="search"
        {...rest}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={cx(
          FIELD,
          '[&::-webkit-search-cancel-button]:hidden',
          large ? 'h-13 rounded-xl pl-12 pr-12 text-base' : 'pl-9 pr-9',
        )}
      />
      {value ? (
        <button
          type="button"
          onClick={() => onChange('')}
          aria-label="Clear search"
          className={cx('absolute top-1/2 -translate-y-1/2 rounded p-0.5 text-subtle hover:text-ink', large ? 'right-4' : 'right-2.5')}
        >
          <X className="size-4" />
        </button>
      ) : (
        shortcut && (
          <kbd className="pointer-events-none absolute top-1/2 right-2.5 -translate-y-1/2 rounded border border-line px-1.5 text-[10px] text-subtle">
            {shortcut}
          </kbd>
        )
      )}
    </div>
  )
}

export interface SegmentOption<T extends string> {
  value: T
  label: ReactNode
  count?: number
}

export function SegmentedControl<T extends string>({
  options, value, onChange, className,
}: { options: SegmentOption<T>[]; value: T; onChange: (value: T) => void; className?: string }) {
  return (
    <div role="tablist" className={cx('no-scrollbar inline-flex max-w-full overflow-x-auto rounded-full bg-[#f3f5f9] p-0.5 shadow-[inset_0_0_0_1px_rgb(10_16_36/0.05)]', className)}>
      {options.map((option) => {
        const active = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(option.value)}
            className={cx(
              'pressable inline-flex h-8 shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3 sm:h-7 text-[13px] leading-none font-medium whitespace-nowrap',
              active ? 'bg-surface text-ink shadow-bevel' : 'text-muted hover:text-ink',
            )}
          >
            {option.label}
            {option.count !== undefined && (
              <span className={cx('rounded-full px-1.5 text-[11px] tabular', active ? 'bg-[#f3f5f9] text-muted' : 'bg-transparent')}>
                {option.count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}

export interface ChipOption<T extends string> {
  value: T
  label: string
  dot?: string
  count?: number
}

/** Quick filters above a list. A chip with nothing behind it is left out unless it is switched on. */
export function FilterChips<T extends string>({
  options, active, onToggle, onClear, label,
}: { options: ChipOption<T>[]; active: T[]; onToggle: (value: T) => void; onClear?: () => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="no-scrollbar -mx-4 flex items-center gap-1.5 overflow-x-auto px-4 py-0.5 sm:mx-0 sm:flex-wrap sm:px-0">
      {options.filter((o) => o.count !== 0 || active.includes(o.value)).map((o) => {
        const on = active.includes(o.value)
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={on}
            onClick={() => onToggle(o.value)}
            className={cx(
              'inline-flex h-8 shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3 text-[13px] font-medium whitespace-nowrap ring-1 ring-inset transition-colors',
              on ? 'bg-ink text-white ring-ink' : 'bg-surface text-ink-2 ring-line-strong hover:bg-hover',
            )}
          >
            {o.dot && <span className={cx('size-1.5 rounded-full', o.dot)} aria-hidden />}
            {o.label}
            {o.count !== undefined && <span className={cx('tabular', on ? 'text-white/70' : 'text-muted')}>{o.count.toLocaleString()}</span>}
          </button>
        )
      })}
      {onClear && active.length > 0 && (
        <button type="button" onClick={onClear} className="h-8 shrink-0 cursor-pointer px-2 text-[13px] font-medium text-primary hover:underline">Clear</button>
      )}
    </div>
  )
}

export function Checkbox({
  checked, indeterminate = false, onChange, label,
}: { checked: boolean; indeterminate?: boolean; onChange: (checked: boolean) => void; label: string }) {
  return (
    <input
      type="checkbox"
      aria-label={label}
      checked={checked}
      ref={(el) => {
        if (el) el.indeterminate = indeterminate
      }}
      onChange={(e) => onChange(e.target.checked)}
      onClick={(e) => e.stopPropagation()}
      className="size-4 cursor-pointer rounded border-line-strong accent-primary"
    />
  )
}
