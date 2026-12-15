import { ArrowRight, BadgeCheck } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Skeleton } from '@propdocs/shared/ui/Feedback'

import { useFill, useSiteContent } from '../api/site'
import { PHOTOS } from '../lib/photos'
import { editable } from '../lib/preview'
import { RichText } from '../lib/rich'

export function AboutPage() {
  const about = useSiteContent()?.about
  const fill = useFill()
  if (!about) {
    return (
      <div className="mx-auto max-w-7xl space-y-6 px-4 py-16 sm:px-6 lg:px-8">
        <Skeleton className="h-12 w-2/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }
  return (
    <>
      <section data-edit="about.hero" className="relative isolate overflow-hidden bg-night">
        <img src={about.hero.image || PHOTOS.HERO} alt="" className="absolute inset-0 -z-10 size-full object-cover" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-night via-night/85 to-night/30" aria-hidden />
        <div className="mx-auto max-w-7xl px-4 py-24 sm:px-6 lg:px-8 lg:py-32">
          <p className="eyebrow text-copper"><span {...editable('eyebrow', about.hero.eyebrow)}>{about.hero.eyebrow}</span></p>
          <h1 className="mt-4 max-w-3xl font-display text-4xl leading-[1.08] font-semibold tracking-tight text-white sm:text-5xl">
            <span {...editable('headline', about.hero.headline)}>{about.hero.headline}</span>
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-8 text-white/75"><span {...editable('intro', about.hero.intro)}>{fill(about.hero.intro)}</span></p>
        </div>
      </section>

      <section data-edit="about.figures" className="border-b border-line bg-surface">
        <dl className="mx-auto grid max-w-7xl grid-cols-2 gap-px bg-line lg:grid-cols-4">
          {about.figures.items.map((f, i) => (
            <div key={`${i}-${f.label}`} className="bg-surface px-6 py-8 text-center">
              <dt className="text-sm text-muted"><span {...editable(`items.${i}.label`, f.label)}>{f.label}</span></dt>
              <dd className="mt-1 font-display text-4xl font-semibold tracking-tight text-ink tabular"><span {...editable(`items.${i}.value`, f.value)}>{fill(f.value)}</span></dd>
            </div>
          ))}
        </dl>
      </section>

      <section data-edit="about.story" className="mx-auto max-w-7xl px-4 py-24 sm:px-6 lg:px-8">
        <div className="grid items-center gap-14 lg:grid-cols-2">
          <div>
            <p className="eyebrow text-copper">Our story</p>
            <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl"><span {...editable('title', about.story.title)}>{about.story.title}</span></h2>
            <RichText text={fill(about.story.body)} className="mt-6 text-lg leading-8 text-muted" />
          </div>
          <div className="overflow-hidden rounded-3xl shadow-pop">
            <img src={about.story.image || PHOTOS.INTERIOR} alt="" loading="lazy" className="aspect-[4/3] w-full object-cover" />
          </div>
        </div>
      </section>

      <section data-edit="about.values" className="bg-surface">
        <div className="mx-auto max-w-7xl px-4 py-24 sm:px-6 lg:px-8">
          <h2 className="font-display text-3xl font-semibold tracking-tight text-ink sm:text-4xl"><span {...editable('title', about.values.title)}>{about.values.title}</span></h2>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {about.values.items.map((v, i) => (
              <article key={`${i}-${v.title}`} className="rounded-2xl bg-canvas p-6 shadow-card">
                <BadgeCheck className="size-6 text-copper" aria-hidden />
                <h3 className="mt-4 font-semibold text-ink"><span {...editable(`items.${i}.title`, v.title)}>{v.title}</span></h3>
                <p className="mt-2 text-sm leading-6 text-muted"><span {...editable(`items.${i}.body`, v.body)}>{fill(v.body)}</span></p>
              </article>
            ))}
          </div>
          <div className="mt-12 flex flex-wrap gap-3">
            <Link to="/#results" className="inline-flex h-12 items-center gap-2 rounded-full bg-night px-6 font-semibold text-white shadow-card hover:bg-night-3">
              Browse properties <ArrowRight className="size-4" aria-hidden />
            </Link>
            <Link to="/contact" className="inline-flex h-12 items-center gap-2 rounded-full bg-surface px-6 font-semibold text-ink shadow-card hover:bg-hover">
              Talk to leasing
            </Link>
          </div>
        </div>
      </section>
    </>
  )
}
