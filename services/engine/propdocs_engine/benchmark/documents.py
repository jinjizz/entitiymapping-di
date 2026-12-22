"""Synthetic documents built around the ways real ones mislead a matcher.

The world is a portfolio of business parks: neighbouring buildings on one street, consecutive codes, shared
postcodes. Each **family** below is one kind of trap, seen in real leasing and property files.

Wording comes in three sets. ``LEARN`` trains the models. ``TUNE`` says the same things differently and was looked at
while the matcher was being developed. ``BLIND`` was written after the matcher was frozen and is the honest one: never
change the matcher to please it. When it stops being a surprise, write a new set.

``truth`` is the set of properties a careful person would file the document under. It is empty when the document is not
about any of ours or does not say, and has several members for a lease or rent roll that covers several buildings.
Filing a document automatically is right only when the set has exactly that one member.
"""

from collections.abc import Callable
from dataclasses import dataclass
from random import Random

from propdocs_engine.matching.scorer import DocumentInput, PropertyRef
from propdocs_engine.seed.address_synth import synth_address
from propdocs_engine.seed.messify import corrupt_code, long_form_address, mangled_label

LEARN, TUNE, BLIND = "LEARN", "TUNE", "BLIND"
POSTCODES = [f"98{n:03d}" for n in range(1, 200, 7)]
OUR_OFFICES = 3  # this many properties double as the landlord's own address

SUBJECT = {
    LEARN: (
        "Premises: {a}, WA {z}",
        "Property: {a}, {z}",
        "Property address: {a}, WA {z}",
        "for the premises located at {a}, WA {z}",
        "Site: {a}, Washington {z}",
    ),
    TUNE: (
        "Leased Premises: {a}, WA {z}",
        "The building is commonly known as {a}, {z}",
        "Subject property: {a}, Washington {z}",
        "Demised premises situated at {a}, WA {z}",
        "Re: {a}, WA {z}",
        "This lease concerns the warehouse at {a}, WA {z}",
        "Location of Premises - {a}, WA {z}",
        "THE DEMISED PREMISES: all that building at {a}, WA {z}",
        "Address of the leased property: {a}, {z}",
        "We are pleased to offer {a}, WA {z} for lease",
        "Tenant takes possession of {a}, WA {z} on the start date",
        "Works order for {a}, WA {z}",
        "Unit address {a}, {z}",
        "{a}, WA {z}, together with the land it stands on (the Premises)",
        "Property known as and numbered {a}, WA {z}",
    ),
    BLIND: (
        "Snagging list for {a}, WA {z}",
        "Keys to {a}, WA {z} were handed over today",
        "Insured location 1 of 1: {a}, WA {z}",
        "Survey of land and buildings lying at {a}, {z}",
        "Occupancy certificate granted for {a}, WA {z}",
        "Rent for {a}, {z} is due monthly",
    ),
}
LANDLORD = {
    LEARN: (
        "Landlord: Northgate Industrial LLC, {a}, WA {z}",
        "Lessor: Northgate Industrial, {a}, {z}",
        "Notices to Landlord: {a}, WA {z}",
    ),
    TUNE: (
        "Northgate Industrial LLC, a Washington company with its principal place of business at {a}, WA {z}",
        "All rent is payable to Northgate Industrial, {a}, WA {z}",
        "Northgate Industrial LLC, {a}, WA {z} (hereinafter called the Lessor)",
        "between Northgate Industrial LLC, whose address is {a}, WA {z}, and the other party named below",
        "Cheques should be sent to Northgate, {a}, {z}",
        "Northgate Asset Services | {a} | WA {z}",
        "Grantor's address for service is {a}, WA {z}",
        "The Landlord's building located at {a}, WA {z} is where notices are received",
        "Prepared at the offices of Northgate, {a}, WA {z}",
        "Return the signed original to {a}, WA {z}",
        "Northgate Industrial, {a}, WA {z}, telephone 206 555 0100",
    ),
    BLIND: (
        "Billed by Northgate Industrial of {a}, WA {z}",
        "Any questions, visit us at {a}, WA {z}",
        "Northgate Industrial (registered in Washington), {a}, WA {z}",
        "Our lawyers' letter was posted from {a}, WA {z}",
        "Signed for the owner at {a}, WA {z}",
    ),
}
OTHER_TENANT_SITE = {
    LEARN: (
        "Tenant: Cascade Logistics, {a}, WA {z}",
        "Tenant's mailing address: {a}, {z}",
    ),
    TUNE: (
        "Cascade Logistics currently operates from {a}, WA {z} and will relocate",
        "Correspondence address for the occupier: {a}, WA {z}",
        "Occupier to vacate its present site, {a}, WA {z}, by June",
        "Deliveries meanwhile to {a}, {z}",
        "The occupier also trades from {a}, WA {z}",
        "Goods in transit are stored at {a}, {z}",
    ),
    BLIND: (
        "The incoming company is moving out of {a}, WA {z}",
        "Overflow parking for staff is at {a}, {z}",
        "Their current warehouse, {a}, WA {z}, will close",
    ),
}
COMPARABLE = {
    LEARN: (
        "Comparable: {a} ({c})",
        "Comparables: {c}, {a}",
    ),
    TUNE: (
        "Recent deals nearby include {a} ({c})",
        "See also our availability at {a}, ref {c}",
        "Similar units: {a}, {c}",
        "Tour this one together with {a} ({c})",
        "Compare with {a}, let last spring ({c})",
        "Within a mile: {a}, {c}",
    ),
    BLIND: (
        "Asking rent is in line with {a} ({c})",
        "The same team recently leased {a}, {c}",
        "Not to be confused with {a} ({c})",
    ),
}
VAGUE = {
    LEARN: (
        "Premises: Building C, Commerce Park",
        "Premises: the space shown in Exhibit A",
    ),
    TUNE: (
        "The space comprises Unit 4 of the Valley Business Center",
        "Demised area as outlined in red on Plan 2",
        "Suite 210 and the adjoining yard",
        "The ground floor unit shaded blue on the drawing",
        "Space marked X on the attached sketch",
        "The rear half of the main warehouse",
    ),
    BLIND: (
        "Bay 7, the mezzanine and two offices",
        "As per the marked-up floor plan",
        "The former cold store",
    ),
}
# A heading has no label: only what follows says whether it is the building or somebody's letterhead.
PITCH = {
    LEARN: (
        "Class A distribution space available now",
        "For lease: {s} square feet of warehouse",
        "Clear height 30 feet, six dock doors",
        "Contact the leasing team to arrange a tour",
    ),
    TUNE: (
        "Modern warehouse space available for immediate occupancy",
        "Now leasing up to {s} square feet",
        "Ten dock doors and ample trailer parking",
        "Call today to schedule a tour of the space",
        "40 foot clear, ESFR sprinklers",
        "{s} SF divisible",
        "Will build to suit",
        "Available in the third quarter, tours by appointment",
        "Heavy power, 2000 amps",
        "{s} square foot high bay facility",
        "Minutes from the port and the interstate",
        "Sublease considered",
    ),
    BLIND: (
        "Rail served, 28 foot eaves",
        "New roof in 2024",
        "{s} feet, can be split in two",
        "Ask us about incentives",
    ),
}
LETTER = {
    LEARN: (
        "Dear tenant,",
        "Thank you for your letter about the parking arrangements.",
        "Please find enclosed the signed copy for your records.",
        "Yours sincerely, Property Accounts",
    ),
    TUNE: (
        "Dear Sir or Madam,",
        "We write further to your letter regarding the annual reconciliation.",
        "Please find enclosed a copy for your records.",
        "Yours faithfully, Lease Administration",
        "To whom it may concern,",
        "This confirms receipt of your insurance certificate.",
        "Call our office with any questions.",
        "Kind regards, Tenant Services",
        "Hello,",
        "We received your request to renew the parking permits.",
        "A receipt is attached.",
        "Thanks, Accounts Team",
    ),
    BLIND: (
        "Good afternoon,",
        "Our cleaners will attend on Friday morning.",
        "The invoice you queried has been cancelled.",
        "Best wishes, Facilities",
    ),
}
BOILERPLATE = {
    LEARN: "The parties agree to the terms and conditions set out in this agreement and its schedules. ",
    TUNE: "Each covenant is independent and shall survive the expiration or earlier termination hereof. ",
    BLIND: "If any provision is held invalid the remainder continues in full force and effect. ",
}
TITLES = ("INDUSTRIAL LEASE AGREEMENT", "MARKETING BROCHURE", "PROPERTY CONDITION INSPECTION REPORT", "SITE PLAN")
TYPES = ("LEASE", "BROCHURE", "INSPECTION_REPORT", "SITE_PLAN")
FILE_NAMES = ("Lease FINAL.pdf", "scan 0{n}.pdf", "Document ({n}).pdf", "signed copy {n}.pdf")
OCR_SLIPS = (("0", "O"), ("1", "l"), ("5", "S"), ("rn", "m"), ("e", "c"), ("i", "l"))


@dataclass(frozen=True)
class Case:
    """One document and the right answer."""

    family: str
    document: DocumentInput
    truth: frozenset[int]


def build_portfolio(count: int, seed: int) -> list[PropertyRef]:
    """Parks of one to six neighbouring buildings with consecutive codes: near misses are everywhere."""
    rng, out, used = Random(seed), [], set()
    while len(out) < count:
        postcode = rng.choice(POSTCODES)
        number, street, _ = synth_address(rng, postcode)
        serial, first = rng.randint(1000, 990_000), int(number)
        for i in range(rng.choice((1, 1, 2, 3, 4, 6))):
            code, place = f"{postcode}-{serial + i:06d}", (first + i * 4, street)
            if code in used or place in used or len(out) == count:
                continue
            used.update((code, place))
            out.append(PropertyRef(len(out) + 1, code, str(first + i * 4), street, postcode,
                                   f"{rng.randint(10**9, 10**10 - 1)}"))
    return out


class Writer:
    """Writes the documents of each family in one set of wording."""

    def __init__(self, portfolio: list[PropertyRef], wording: str, seed: int) -> None:
        self.rng, self.wording, self.all = Random(f"{seed}-{wording}"), wording, portfolio
        self.offices, self.targets = portfolio[:OUR_OFFICES], portfolio[OUR_OFFICES:]
        self.streets = {(p.street_number, p.street_name) for p in portfolio}

    @staticmethod
    def case(document: DocumentInput, *about: PropertyRef) -> Case:
        """A document and what it is about. ``build_cases`` fills in the family name."""
        return Case("", document, frozenset(p.id for p in about))

    # -- pieces ------------------------------------------------------------------------------
    def say(self, phrases: dict[str, tuple[str, ...]], prop: PropertyRef | None = None, address: str = "") -> str:
        text = self.rng.choice(phrases[self.wording])
        if prop is None:
            return text
        return text.format(a=address or f"{prop.street_number} {prop.street_name}", z=prop.zipcode,
                           c=prop.property_code)

    def pick(self, *exclude: PropertyRef) -> PropertyRef:
        while (prop := self.rng.choice(self.targets)) in exclude:
            pass
        return prop

    def document(self, lines: list[str], name: str = "", folder: str = "misc") -> DocumentInput:
        kind = self.rng.randrange(len(TYPES))
        name = name or self.rng.choice(FILE_NAMES).format(n=self.rng.randint(10, 99))
        return DocumentInput(name, folder, "\n".join([TITLES[kind], *lines]), TYPES[kind])

    def slip(self, text: str, rate: float = 0.06) -> str:
        """Misread characters the way OCR does."""
        for right, wrong in OCR_SLIPS:
            text = "".join(wrong if part == right and self.rng.random() < rate else part
                           for part in _split_keep(text, right))
        return text

    # -- families: ordinary documents ----------------------------------------------------------
    def code_and_address(self, p: PropertyRef) -> Case:
        return self.case(self.document([self.say(SUBJECT, p), f"Property code: {p.property_code}"]), p)

    def address_only(self, p: PropertyRef) -> Case:
        return self.case(self.document([self.say(SUBJECT, p)]), p)

    def misspelt_address(self, p: PropertyRef) -> Case:
        label = mangled_label(self.rng, p.street_number, p.street_name)
        return self.case(self.document([self.say(SUBJECT, p, label)]), p)

    def mistyped_code(self, p: PropertyRef) -> Case:
        """In a park with consecutive codes, one wrong digit is often the neighbour's code."""
        bad = corrupt_code(self.rng, p.property_code)
        address = long_form_address(p.street_number, p.street_name)
        return self.case(self.document([self.say(SUBJECT, p, address)], name=f"{bad} lease.pdf"), p)

    def poor_scan(self, p: PropertyRef) -> Case:
        lines = [self.say(SUBJECT, p), f"Property code: {p.property_code}", "Signed and dated."]
        return self.case(self.document([self.slip(line) for line in lines]), p)

    def address_on_a_late_page(self, p: PropertyRef) -> Case:
        opening = self.say(LANDLORD, self.rng.choice(self.offices))
        return self.case(self.document([opening, BOILERPLATE[self.wording] * 80, self.say(SUBJECT, p)]), p)

    def address_in_the_file_name(self, p: PropertyRef) -> Case:
        name = f"{p.street_number} {p.street_name} brochure.pdf"
        return self.case(self.document(["Class A distribution space available."], name=name), p)

    def heading_address(self, p: PropertyRef) -> Case:
        """A brochure: the address is the headline and nothing labels it."""
        size = self.rng.randrange(8_000, 90_000, 500)
        pitch = [line.format(s=size) for line in self.rng.sample(PITCH[self.wording], 3)]
        return self.case(self.document([f"{p.street_number} {p.street_name}, WA {p.zipcode}", *pitch]), p)

    # -- families: several addresses, one subject -----------------------------------------------
    def landlord_and_premises(self, p: PropertyRef) -> Case:
        return self.case(self.document([self.say(LANDLORD, self.rng.choice(self.offices)), self.say(SUBJECT, p)]), p)

    def tenant_and_premises(self, p: PropertyRef) -> Case:
        return self.case(self.document([self.say(OTHER_TENANT_SITE, self.pick(p)), self.say(SUBJECT, p)]), p)

    def comparable_quoted(self, p: PropertyRef) -> Case:
        return self.case(self.document([self.say(SUBJECT, p), self.say(COMPARABLE, self.pick(p))]), p)

    def wrong_folder(self, p: PropertyRef) -> Case:
        return self.case(self.document([self.say(SUBJECT, p)], folder=self.pick(p).property_code), p)

    # -- families: no single right answer, so filing one automatically is an error --------------------
    def only_the_landlord(self, _: PropertyRef) -> Case:
        """The failure that started this benchmark: the only address belongs to somebody else."""
        return self.case(self.document([self.say(LANDLORD, self.rng.choice(self.offices)), self.say(VAGUE)]))

    def letterhead(self, _: PropertyRef) -> Case:
        office = self.rng.choice(self.offices)
        head = ["Northgate Industrial", f"{office.street_number} {office.street_name}, WA {office.zipcode}", ""]
        return self.case(self.document([*head, *self.rng.sample(LETTER[self.wording], 3)]))

    def wrong_folder_no_address(self, p: PropertyRef) -> Case:
        return self.case(self.document([self.say(VAGUE)], folder=p.property_code))

    def not_our_building(self, p: PropertyRef) -> Case:
        """Same street and postcode as one of ours, a house number we do not own."""
        while ((number := str(int(p.street_number) + self.rng.choice((-30, -14, 14, 26, 58)))), p.street_name) \
                in self.streets:
            pass
        return self.case(self.document([self.say(SUBJECT, p, f"{number} {p.street_name}")]))

    def several_buildings(self, p: PropertyRef) -> Case:
        other = self.pick(p)
        lines = [self.say(SUBJECT, prop) for prop in (p, other)]
        return self.case(self.document(lines, name="Master lease.pdf"), p, other)

    def rent_roll(self, _: PropertyRef) -> Case:
        listed = self.rng.sample(self.targets, 6)
        rows = [f"{q.property_code}  {q.street_number} {q.street_name}  $1.05" for q in listed]
        return self.case(self.document(["PORTFOLIO RENT ROLL", *rows], name="Rent roll Q3.pdf"), *listed)

    def unrelated(self, _: PropertyRef) -> Case:
        lines = ["Vendor invoice", "Billing address: 1200 Corporate Plaza, Dallas, TX 75201",
                 f"Reference {self.rng.randint(10_000, 99_999)}"]
        return self.case(self.document(lines, name="Invoice 114.pdf"))


def _split_keep(text: str, token: str) -> list[str]:
    parts = text.split(token)
    return [piece for i, part in enumerate(parts) for piece in ((token, part) if i else (part,))]


Family = Callable[[Writer, PropertyRef], Case]
FAMILIES: dict[str, Family] = {name: getattr(Writer, name) for name in (
    "code_and_address", "address_only", "misspelt_address", "mistyped_code", "poor_scan", "address_on_a_late_page",
    "address_in_the_file_name", "heading_address", "landlord_and_premises", "tenant_and_premises",
    "comparable_quoted", "wrong_folder", "only_the_landlord", "letterhead", "wrong_folder_no_address",
    "not_our_building", "several_buildings", "rent_roll", "unrelated")}


def build_cases(portfolio: list[PropertyRef], wording: str, per_family: int, seed: int) -> list[Case]:
    """``per_family`` documents of every family, in one set of wording."""
    writer = Writer(portfolio, wording, seed)
    cases = []
    for name, family in FAMILIES.items():
        for _ in range(per_family):
            case = family(writer, writer.pick())
            cases.append(Case(name, case.document, case.truth))
    return cases
