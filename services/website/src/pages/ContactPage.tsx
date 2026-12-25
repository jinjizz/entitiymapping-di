import { CheckCircle2, Clock, Mail, MapPin, Phone, Send } from 'lucide-react'
import { useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { newRequestKey, postOnce } from '@propdocs/shared/api/client'
import { Button } from '@propdocs/shared/ui/Button'
import { Input, Select } from '@propdocs/shared/ui/Form'

import { useFill, useSiteContent } from '../api/site'
import { editable } from '../lib/preview'

const TOPICS = [
  { value: 'LEASING', label: 'Leasing space' },
  { value: 'TOUR', label: 'Book a tour' },
  { value: 'DOCUMENTS', label: 'Documents for a building' },
  { value: 'GENERAL', label: 'Something else' },
]
const EMPTY = { name: '', email: '', phone: '', company: '', message: '', website: '' }

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-ink-2">{label}{hint && <span className="ml-1 font-normal text-subtle">{hint}</span>}</span>
      <div className="mt-1.5">{children}</div>
    </label>
  )
}

export function ContactPage() {
  const [params] = useSearchParams()
  const site = useSiteContent()
  const fill = useFill()
  const copy = site?.contact
  const contact = site?.company.contact
  const [form, setForm] = useState(EMPTY)
  const [topic, setTopic] = useState(params.get('topic') ?? 'LEASING')
  const [property, setProperty] = useState(params.get('property') ?? '')
  const [state, setState] = useState<'idle' | 'sending' | 'sent'>('idle')
  const [error, setError] = useState<string | null>(null)
  // One key per message, so pressing Send again after a bad connection never files it twice.
  const sent = useRef({ message: '', key: '' })
  const set = (key: keyof typeof EMPTY) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    if (form.message.trim().length < 10) return setError('Please tell us a little more (at least 10 characters).')
    setState('sending')
    try {
      const message = { ...form, topic, property_code: property || null }
      const text = JSON.stringify(message)
      if (sent.current.message !== text) sent.current = { message: text, key: newRequestKey() }
      await postOnce('/api/listings/enquiries', message, sent.current.key)
      setState('sent')
    } catch (e) {
      setState('idle')
      setError(e instanceof Error ? e.message : 'Something went wrong. Please call us instead.')
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div data-edit="contact.hero" className="max-w-2xl">
        <p className="eyebrow text-copper">Contact</p>
        <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-ink sm:text-5xl"><span {...editable('title', copy?.hero.title)}>{copy?.hero.title}</span></h1>
        <p className="mt-4 text-lg leading-8 text-muted"><span {...editable('intro', copy?.hero.intro)}>{fill(copy?.hero.intro)}</span></p>
      </div>

      <div className="mt-12 grid gap-8 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div data-edit="contact.form" className="rounded-3xl bg-surface p-6 shadow-card sm:p-8">
          {state === 'sent' ? (
            <div className="py-10 text-center" role="status">
              <CheckCircle2 className="mx-auto size-12 text-ok" aria-hidden />
              <h2 className="mt-4 font-display text-2xl font-semibold text-ink">{copy?.form.success_title}</h2>
              <p className="mx-auto mt-2 max-w-md text-muted">{fill(copy?.form.success_body)}</p>
              <div className="mt-6 flex justify-center gap-3">
                <Link to="/#results" className="inline-flex h-11 items-center rounded-full bg-night px-5 text-sm font-semibold text-white hover:bg-night-3">Browse properties</Link>
                <button type="button" onClick={() => { setForm(EMPTY); setState('idle') }} className="inline-flex h-11 items-center rounded-full px-5 text-sm font-semibold text-ink shadow-card hover:bg-hover">
                  Send another
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-5" noValidate={false}>
              <h2 className="font-display text-2xl font-semibold text-ink">{copy?.form.title}</h2>
              <div className="grid gap-5 sm:grid-cols-2">
                <Field label="Your name"><Input required minLength={2} maxLength={120} autoComplete="name" value={form.name} onChange={set('name')} /></Field>
                <Field label="Email"><Input required type="email" maxLength={200} autoComplete="email" value={form.email} onChange={set('email')} /></Field>
                <Field label="Phone" hint="(optional)"><Input type="tel" maxLength={40} autoComplete="tel" value={form.phone} onChange={set('phone')} /></Field>
                <Field label="Company" hint="(optional)"><Input maxLength={120} autoComplete="organization" value={form.company} onChange={set('company')} /></Field>
                <Field label="What is it about?">
                  <Select value={topic} onChange={(e) => setTopic(e.target.value)}>
                    {TOPICS.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                  </Select>
                </Field>
                <Field label="Property code" hint="(optional)"><Input maxLength={40} placeholder="e.g. 98001-900650" value={property} onChange={(e) => setProperty(e.target.value)} className="font-mono" /></Field>
              </div>
              <Field label="Message">
                <textarea
                  required
                  minLength={10}
                  maxLength={4000}
                  rows={5}
                  value={form.message}
                  onChange={set('message')}
                  placeholder="Size, timing, market, anything else we should know"
                  className="w-full resize-y rounded-lg bg-surface px-3 py-2 text-sm text-ink shadow-card-strong outline-none ring-inset focus:ring-2 focus:ring-primary"
                />
              </Field>
              {/* Honeypot: hidden from people, filled by bots; the server drops those messages. */}
              <input type="text" name="website" tabIndex={-1} autoComplete="off" value={form.website} onChange={set('website')} className="hidden" aria-hidden />
              {error && <p className="rounded-lg bg-bad-soft p-3 text-sm text-bad" role="alert">{error}</p>}
              <div className="flex flex-wrap items-center justify-between gap-4">
                <p className="max-w-sm text-xs leading-5 text-subtle">{copy?.form.privacy}</p>
                <Button type="submit" variant="brand" size="lg" loading={state === 'sending'} trailing={<Send className="size-4" />}>
                  {copy?.form.button ?? 'Send'}
                </Button>
              </div>
            </form>
          )}
        </div>

        <aside data-edit="company.contact" className="space-y-4 self-start rounded-3xl bg-night p-6 text-white shadow-pop sm:p-8">
          <h2 className="font-display text-xl font-semibold">Leasing office</h2>
          <a href={`tel:${(contact?.phone ?? '').replace(/[^+\d]/g, '')}`} className="flex items-center gap-3 rounded-xl bg-white/5 p-4 ring-1 ring-white/10 hover:bg-white/10">
            <Phone className="size-5 text-copper" aria-hidden /> <span><span className="block text-xs text-white/55">Call</span>{contact?.phone}</span>
          </a>
          <a href={`mailto:${contact?.email ?? ''}`} className="flex items-center gap-3 rounded-xl bg-white/5 p-4 ring-1 ring-white/10 hover:bg-white/10">
            <Mail className="size-5 text-copper" aria-hidden /> <span><span className="block text-xs text-white/55">Email</span>{contact?.email}</span>
          </a>
          <a
            href={`https://www.openstreetmap.org/search?query=${encodeURIComponent(contact?.office ?? '')}`}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-3 rounded-xl bg-white/5 p-4 ring-1 ring-white/10 hover:bg-white/10"
          >
            <MapPin className="size-5 shrink-0 text-copper" aria-hidden /> <span><span className="block text-xs text-white/55">Office · open map</span>{contact?.office}</span>
          </a>
          <p className="flex items-center gap-3 px-4 text-sm text-white/70"><Clock className="size-5 text-copper" aria-hidden /> {contact?.hours}</p>
        </aside>
      </div>
    </div>
  )
}
