/**
 * Stock photography shared by the public site and the console, bundled by the website under /images.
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

/** The same building always gets the same photo, so cards, detail pages and the console agree. */
export function photoFor(seed: number, offset = 0): string {
  const index = (((seed + offset) % EXTERIORS.length) + EXTERIORS.length) % EXTERIORS.length
  return EXTERIORS[index]
}
