"""The website's editable pages: their fixed sections, the fields inside them and the default wording.

The website falls back to these defaults until something is published, so an empty database still renders a
full site. Field rules and kinds are in ``definitions.py``.
"""

from propdocs_api.site.definitions import field

_PILLAR = [field("title", "Title", max_len=50), field("body", "Text", "textarea", 200)]
_FIGURE = [field("value", "Figure", max_len=16, help="A number or short value, e.g. 24 or {markets}"),
           field("label", "Label", max_len=40)]

PAGES: dict[str, dict] = {
    "home": {
        "label": "Home page",
        "path": "/",
        "sections": [
            {"id": "hero", "label": "Top banner", "fields": [
                field("eyebrow", "Small heading", max_len=60),
                field("headline", "Headline", max_len=90),
                field("subhead", "Introduction", "textarea", 280),
                field("search_placeholder", "Search box hint", max_len=60),
                field("image", "Background photo", "image"),
            ]},
            {"id": "pillars", "label": "Why Northgate", "fields": [
                field("title", "Section title", max_len=80),
                field("items", "Reasons", "list", min=3, max_items=3, item_fields=_PILLAR),
                field("image", "Photo", "image"),
                field("badge", "Note on the photo", "textarea", 160),
            ]},
            {"id": "steps", "label": "How documents get here", "fields": [
                field("items", "Steps", "list", min=4, max_items=4, item_fields=_PILLAR),
            ]},
            {"id": "markets", "label": "Markets", "fields": [
                field("title", "Section title", max_len=80), field("intro", "Introduction", "textarea", 240)]},
            {"id": "cta", "label": "Call to action", "fields": [
                field("title", "Title", max_len=80), field("body", "Text", "textarea", 220),
                field("button", "Button label", max_len=30), field("image", "Background photo", "image")]},
        ],
        "defaults": {
            "hero": {"eyebrow": "Puget Sound industrial portfolio",
                     "headline": "Industrial space, ready when your operation is.",
                     "subhead": "Warehouse, distribution and flex buildings across {markets} Puget Sound markets. "
                                "Every brochure, site plan and floor plan is verified by our team before it is "
                                "published.",
                     "search_placeholder": "Address, city, ZIP or property code", "image": "/images/hero.jpg"},
            "pillars": {"title": "Leasing information you can rely on", "items": [
                {"title": "Verified documents", "body": "Every brochure and plan is matched to its building and "
                                                        "checked by a person before it appears here."},
                {"title": "Always current", "body": "Documents withdrawn or replaced at source come off the "
                                                    "listing automatically, so you never act on a stale plan."},
                {"title": "One leasing team", "body": "Quote any property code and the same team answers, "
                                                      "within one business day."}],
                "image": "/images/interior.jpg",
                "badge": "Every document here was matched to its building and approved before it was published."},
            "steps": {"items": [
                {"title": "Collected", "body": "From the shared drives where brokers and asset managers keep them."},
                {"title": "Matched", "body": "Each file is read and matched to its building by code, parcel and "
                                             "address."},
                {"title": "Reviewed", "body": "Anything uncertain goes to a person. Private documents never "
                                              "qualify."},
                {"title": "Published", "body": "Only approved, public document types reach this site."}]},
            "markets": {"title": "Where we operate",
                        "intro": "Infill and last-mile locations close to the ports, I-5 and I-405 corridors."},
            "cta": {"title": "Looking for space in the Puget Sound?",
                    "body": "Tell us your size, timing and market. Our leasing team shortlists buildings and sends "
                            "the documents directly.", "button": "Talk to leasing", "image": "/images/cta.jpg"},
        },
    },
    "about": {
        "label": "About us",
        "path": "/about",
        "sections": [
            {"id": "hero", "label": "Top banner", "fields": [
                field("eyebrow", "Small heading", max_len=60), field("headline", "Headline", max_len=90),
                field("intro", "Introduction", "textarea", 280), field("image", "Background photo", "image")]},
            {"id": "story", "label": "Our story", "fields": [
                field("title", "Title", max_len=80), field("body", "Story", "rich", 1600),
                field("image", "Photo", "image")]},
            {"id": "figures", "label": "Key figures", "fields": [
                field("items", "Figures", "list", min=2, max_items=4, item_fields=_FIGURE)]},
            {"id": "values", "label": "What we stand for", "fields": [
                field("title", "Title", max_len=80),
                field("items", "Values", "list", min=2, max_items=6, item_fields=_PILLAR)]},
        ],
        "defaults": {
            "hero": {"eyebrow": "About Northgate", "headline": "Industrial space, leased with documents you can trust.",
                     "intro": "We lease warehouse, distribution and flex buildings across the Puget Sound, and we "
                              "publish only documents a person has checked.", "image": "/images/exterior-05.jpg"},
            "story": {"title": "Why we built it this way",
                      "body": "Brokers and tenants lose days chasing the right brochure or site plan. Files live in "
                              "shared drives under inconsistent names, and the wrong plan can cost a deal.\n\n"
                              "So every document on this site is **matched to its building** and, when the match is "
                              "not certain, **approved by a person** before it is published. If a file is withdrawn "
                              "at source, it comes off the listing.\n\n"
                              "Looking for something specific? [Search the properties](/#results) or "
                              "[talk to leasing](/contact).",
                      "image": "/images/interior.jpg"},
            "figures": {"items": [{"value": "{buildings}", "label": "Listed buildings"},
                                  {"value": "{markets}", "label": "Puget Sound markets"},
                                  {"value": "{documents}", "label": "Verified documents"},
                                  {"value": "1 day", "label": "Leasing reply time"}]},
            "values": {"title": "What we stand for", "items": [
                {"title": "Accuracy first", "body": "A document is published only with a confident match or a "
                                                    "person's approval."},
                {"title": "No stale paperwork", "body": "Replaced or withdrawn files leave the site automatically."},
                {"title": "Straight answers", "body": "One leasing team, one reply within a business day."}]},
        },
    },
    "contact": {
        "label": "Contact page",
        "path": "/contact",
        "sections": [
            {"id": "hero", "label": "Top banner", "fields": [
                field("title", "Headline", max_len=80), field("intro", "Introduction", "textarea", 240)]},
            {"id": "form", "label": "Enquiry form", "fields": [
                field("title", "Form title", max_len=60), field("button", "Send button label", max_len=30),
                field("success_title", "After sending: title", max_len=60),
                field("success_body", "After sending: text", "textarea", 200),
                field("privacy", "Privacy note", "textarea", 240)]},
        ],
        "defaults": {
            "hero": {"title": "Talk to leasing",
                     "intro": "Tell us what you need: size, timing and market. We reply within one business day, "
                              "or call us on {phone}."},
            "form": {"title": "Send an enquiry", "button": "Send enquiry",
                     "success_title": "Thank you, we have your enquiry",
                     "success_body": "Our leasing team will reply within one business day. If it is urgent, call "
                                     "{phone}.",
                     "privacy": "We use your details only to answer this enquiry and never share them."},
        },
    },
    "property": {
        "label": "Property page",
        "path": "/properties/36",
        "sections": [
            {"id": "documents", "label": "Documents panel", "fields": [
                field("verified_badge", "Verified badge", max_len=40),
                field("empty_title", "No documents: title", max_len=60),
                field("empty_body", "No documents: text", "textarea", 200)]},
            {"id": "leasing", "label": "Leasing card", "fields": [
                field("title", "Title", max_len=60), field("body", "Text", "textarea", 200),
                field("button", "Button label", max_len=30)]},
        ],
        "defaults": {
            "documents": {"verified_badge": "Verified by our team", "empty_title": "Documents are being prepared",
                          "empty_body": "Brochures and plans for this building are not published yet. Contact "
                                        "leasing and we will send them directly."},
            "leasing": {"title": "Interested in this building?",
                        "body": "Quote the property code and our leasing team will respond within one business day.",
                        "button": "Request a tour"},
        },
    },
    "company": {
        "label": "Contact details & footer",
        "path": "/",
        "sections": [
            {"id": "announcement", "label": "Announcement bar", "fields": [
                field("text", "Message", max_len=120, optional=True, help="Leave empty to hide the bar"),
                field("link", "Link", "url", optional=True, help="Optional: /contact or https://…")]},
            {"id": "contact", "label": "Leasing contact", "fields": [
                field("email", "Leasing email", "email"), field("phone", "Leasing phone", "phone", 30),
                field("office", "Office address", max_len=120), field("hours", "Office hours", max_len=60)]},
            {"id": "footer", "label": "Footer", "fields": [
                field("blurb", "About text", "textarea", 240), field("notice", "Legal notice", "textarea", 300)]},
        ],
        "defaults": {
            "announcement": {"text": "", "link": ""},
            "contact": {"email": "leasing@northgate.example", "phone": "+1 (206) 555-0142",
                        "office": "1201 Third Avenue, Suite 400, Seattle, WA 98101", "hours": "Mon–Fri, 8am–6pm PT"},
            "footer": {"blurb": "Warehouse, distribution and flex space across the Puget Sound. Every document "
                                "on this site is reviewed before it is published.",
                       "notice": "Demonstration build. Northgate Industrial is a fictional brand. Property "
                                 "attributes derive from King County public data (CC0); street addresses, property "
                                 "codes and documents are synthetic."},
        },
    },
}
