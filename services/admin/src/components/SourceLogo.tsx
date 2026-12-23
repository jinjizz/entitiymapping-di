import { HardDrive } from 'lucide-react'

/** Official product marks for document sources. Files and their licences: /integrations/CREDITS.txt. */
const BRANDS = {
  SHAREPOINT: { logo: '/integrations/sharepoint.svg', product: 'Microsoft SharePoint' },
  GOOGLE_DRIVE: { logo: '/integrations/googledrive.svg', product: 'Google Drive' },
  MCP_REMOTE: { logo: '/integrations/modelcontextprotocol.svg', product: 'Any MCP server' },
} as const

export type SourceBrand = { logo?: string; product: string }

/** The product behind a source. A mounted share is usually an export of SharePoint or Drive (the demo's two are),
 * so when its name says which, it carries that product's mark; any other share stays a plain network share. */
export function sourceBrand(kind?: string, name = ''): SourceBrand {
  if (kind && kind in BRANDS) return BRANDS[kind as keyof typeof BRANDS]
  if (/sharepoint/i.test(name)) return { ...BRANDS.SHAREPOINT, product: 'SharePoint library, mounted share' }
  if (/google drive|gdrive/i.test(name)) return { ...BRANDS.GOOGLE_DRIVE, product: 'Google Drive folder, mounted share' }
  if (kind === 'MCP_REMOTE' || /\bmcp\b/i.test(name)) return BRANDS.MCP_REMOTE
  return { product: 'Mounted network share' }
}

/** A source's product mark at icon size. `fallback` draws a drive icon for plain shares; inline uses leave it off. */
export function SourceLogo({ kind, name, className = 'size-4', fallback = false }:
  { kind?: string; name?: string; className?: string; fallback?: boolean }) {
  const brand = sourceBrand(kind, name)
  if (brand.logo) return <img src={brand.logo} alt={brand.product} title={brand.product} width={16} height={16} className={`${className} shrink-0 object-contain`} />
  return fallback ? <HardDrive className={`${className} shrink-0 text-primary`} aria-label={brand.product} /> : null
}
