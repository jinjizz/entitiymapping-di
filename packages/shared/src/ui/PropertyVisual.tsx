const PALETTES = [
  { sky: ['#3f5f7f', '#b9cad8'], wall: '#eef0f2', accent: '#c8693a' },
  { sky: ['#4a515e', '#c9cdd3'], wall: '#f1efeb', accent: '#2b5d8f' },
  { sky: ['#35524a', '#b3c7bf'], wall: '#eef1ee', accent: '#c8693a' },
  { sky: ['#57506a', '#c8c3d6'], wall: '#f0eff3', accent: '#2b5d8f' },
  { sky: ['#6a5a49', '#dccdb9'], wall: '#f3f0ea', accent: '#3a3f4b' },
]

/** Deterministic warehouse illustration: every listing gets a consistent visual without stock photography. */
export function PropertyVisual({ seed, className }: { seed: number; className?: string }) {
  const palette = PALETTES[seed % PALETTES.length]
  const docks = 4 + (seed % 5)
  const width = 200 + (seed % 4) * 20
  const left = (320 - width) / 2
  const dockWidth = (width - 30) / docks
  const gradient = `pv-sky-${seed}`
  return (
    <svg viewBox="0 0 320 180" className={className} role="img" aria-label="Industrial building illustration" preserveAspectRatio="xMidYMid slice">
      <defs>
        <linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={palette.sky[0]} />
          <stop offset="100%" stopColor={palette.sky[1]} />
        </linearGradient>
      </defs>
      <rect width="320" height="180" fill={`url(#${gradient})`} />
      <rect x="0" y="140" width="320" height="40" fill="#d8dadd" />
      <rect x="0" y="150" width="320" height="2" fill="#c3c6cb" />
      <rect x={left} y="72" width={width} height="70" fill={palette.wall} />
      <rect x={left - 4} y="66" width={width + 8} height="7" fill="#7b8089" />
      <rect x={left} y="80" width={width} height="3" fill={palette.accent} opacity="0.85" />
      {Array.from({ length: docks }, (_, i) => (
        <g key={i}>
          <rect x={left + 15 + i * dockWidth} y="104" width={dockWidth - 8} height="38" fill="#9ca1a9" />
          <rect x={left + 15 + i * dockWidth} y="104" width={dockWidth - 8} height="3" fill="#7b8089" />
        </g>
      ))}
      <rect x={left + width - 42} y="88" width="30" height="12" fill="#5b7c99" opacity="0.75" />
    </svg>
  )
}
