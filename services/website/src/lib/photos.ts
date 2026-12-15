/**
 * Stock photography for the public site, bundled under /images so the site never depends on a third-party host.
 * The photos are illustrative, not of the listed buildings; credits and licences are in /images/CREDITS.txt.
 */
const EXTERIORS = [
  '/images/exterior-01.jpg',
  '/images/exterior-02.jpg',
  '/images/exterior-03.jpg',
  '/images/exterior-04.jpg',
  '/images/exterior-05.jpg',
  '/images/exterior-06.jpg',
]

export const PHOTOS = {
  HERO: '/images/hero.jpg',
  INTERIOR: '/images/interior.jpg',
  CTA: '/images/cta.jpg',
  CREDITS: '/images/CREDITS.txt',
}

/** The same building always gets the same photo, so cards and detail pages agree. */
export function photoFor(seed: number, offset = 0): string {
  const index = (((seed + offset) % EXTERIORS.length) + EXTERIORS.length) % EXTERIORS.length
  return EXTERIORS[index]
}

/** A few distinct photos for a detail-page gallery, starting with the one the card showed. */
export function galleryFor(seed: number): string[] {
  return [photoFor(seed), photoFor(seed, 1), PHOTOS.INTERIOR]
}
