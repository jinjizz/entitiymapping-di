import { LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

import { cx } from '../lib/format'

export type ButtonVariant = 'primary' | 'brand' | 'secondary' | 'ghost' | 'danger' | 'success'
export type ButtonSize = 'xs' | 'sm' | 'md' | 'lg'

/* Lit-surface buttons: depth is a shadow stack, so there is no border. Hover steps the fill one
 * notch and never touches the shadow, so a button never appears to jump; press scales to 0.96. */
const VARIANTS: Record<ButtonVariant, string> = {
  primary: 'bg-primary text-white shadow-primary hover:bg-primary-hover',
  brand: 'bg-copper text-white shadow-[0_0_0_1px_var(--color-copper-dark),0_6px_14px_-4px_rgb(192_97_43/0.45),inset_0_1px_0_rgb(255_255_255/0.22)] hover:bg-copper-dark',
  secondary: 'bg-surface text-ink shadow-bevel hover:bg-[#f7f8fb]',
  ghost: 'text-muted hover:bg-hover hover:text-ink',
  danger: 'bg-bad/10 text-bad shadow-[0_0_0_1px_color-mix(in_srgb,var(--color-bad)_22%,transparent)] hover:bg-bad/15',
  success: 'bg-ok text-white shadow-[0_0_0_1px_#15803d,0_6px_14px_-4px_rgb(22_163_74/0.4),inset_0_1px_0_rgb(255_255_255/0.22)] hover:bg-ok/90',
}

const SIZES: Record<ButtonSize, string> = {
  xs: 'h-6 px-2.5 text-xs gap-1 [&_svg]:size-3',
  sm: 'h-8 px-3 text-sm gap-1.5',
  md: 'h-9 px-3.5 text-sm gap-1.5',
  lg: 'h-10 px-4 text-sm gap-2',
}

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ButtonSize
  loading?: boolean
  icon?: ReactNode
  trailing?: ReactNode
}

export function Button({
  variant = 'secondary', size = 'md', loading = false, icon, trailing, className, children, disabled, ...rest
}: Props) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || loading}
      className={cx(
        'pressable inline-flex shrink-0 cursor-pointer items-center justify-center rounded-full leading-none font-medium whitespace-nowrap select-none',
        'disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:shrink-0',
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
    >
      {loading ? <LoaderCircle className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
      {trailing}
    </button>
  )
}

export function IconButton({
  label, className, children, ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      {...rest}
      className={cx(
        'pressable inline-flex size-8 cursor-pointer items-center justify-center rounded-full text-muted',
        'hover:bg-hover hover:text-ink disabled:opacity-40',
        className,
      )}
    >
      {children}
    </button>
  )
}
