/**
 * Stock photography for the public site, bundled under /images so the site never depends on a third-party host.
 * The photos are illustrative, not of the listed buildings; credits and licences are in /images/CREDITS.txt.
 */
import { photoFor } from '@propdocs/shared/lib/photos'

export { photoFor }

export const PHOTOS = {
  HERO: '/images/hero.jpg',
  INTERIOR: '/images/interior.jpg',
  CTA: '/images/cta.jpg',
  CREDITS: '/images/CREDITS.txt',
}

/** A few distinct photos for a detail-page gallery, starting with the one the card showed. */
export function galleryFor(seed: number): string[] {
  return [photoFor(seed), photoFor(seed, 1), PHOTOS.INTERIOR]
}
