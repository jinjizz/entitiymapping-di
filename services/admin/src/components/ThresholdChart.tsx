import type { CurvePoint } from '@propdocs/shared/api/types'

const WIDTH = 640
const HEIGHT = 260
const PAD = { top: 16, right: 20, bottom: 34, left: 44 }
const PLOT_W = WIDTH - PAD.left - PAD.right
const PLOT_H = HEIGHT - PAD.top - PAD.bottom
const Y_MIN = 0.4

interface Props {
  curve: CurvePoint[]
  current: number
  recommended: number | null
}

/** Precision and share of linkable documents automated, for every candidate auto-accept threshold. */
export function ThresholdChart({ curve, current, recommended }: Props) {
  const xs = curve.map((p) => p.threshold)
  const xMin = Math.min(...xs)
  const xMax = Math.max(...xs)
  const x = (t: number) => PAD.left + ((t - xMin) / (xMax - xMin)) * PLOT_W
  const y = (v: number) => PAD.top + (1 - (Math.max(v, Y_MIN) - Y_MIN) / (1 - Y_MIN)) * PLOT_H
  const path = (key: 'precision' | 'recall') =>
    curve.map((p, i) => `${i ? 'L' : 'M'}${x(p.threshold).toFixed(1)},${y(p[key]).toFixed(1)}`).join(' ')
  const area = `${path('recall')} L${x(xMax).toFixed(1)},${y(Y_MIN)} L${x(xMin).toFixed(1)},${y(Y_MIN)} Z`
  const yTicks = [0.4, 0.6, 0.8, 1]
  const xTicks = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1].filter((t) => t >= xMin && t <= xMax)

  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="w-full" role="img" aria-label="Precision and automation share by threshold">
      {yTicks.map((t) => (
        <g key={t}>
          <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y(t)} y2={y(t)} stroke="#e5e7eb" />
          <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#6b7280">{Math.round(t * 100)}%</text>
        </g>
      ))}
      {xTicks.map((t) => (
        <text key={t} x={x(t)} y={HEIGHT - 12} textAnchor="middle" fontSize="11" fill="#6b7280">{t.toFixed(1)}</text>
      ))}
      <path d={area} fill="#2b5d8f" opacity="0.08" />
      <path d={path('recall')} fill="none" stroke="#2b5d8f" strokeWidth="2" opacity="0.6" />
      <path d={path('precision')} fill="none" stroke="#1a7f4b" strokeWidth="2.5" />
      {recommended !== null && (
        <line x1={x(recommended)} x2={x(recommended)} y1={PAD.top} y2={PAD.top + PLOT_H} stroke="#b45309" strokeDasharray="4 3" strokeWidth="1.5" />
      )}
      <line x1={x(current)} x2={x(current)} y1={PAD.top} y2={PAD.top + PLOT_H} stroke="#16181d" strokeWidth="1.5" />
      <rect x={x(current) + 4} y={PAD.top} width="62" height="18" rx="4" fill="#16181d" />
      <text x={x(current) + 35} y={PAD.top + 12.5} textAnchor="middle" fontSize="11" fill="#fff">live {current.toFixed(2)}</text>
    </svg>
  )
}
