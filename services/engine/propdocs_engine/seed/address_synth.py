"""Deterministic, plausible King County street addresses (the Kaggle file has none)."""

from random import Random

CITY_BY_ZIP_PREFIX: dict[str, str] = {
    "98001": "Auburn", "98002": "Auburn", "98092": "Auburn", "98003": "Federal Way", "98023": "Federal Way",
    "98004": "Bellevue", "98005": "Bellevue", "98006": "Bellevue", "98007": "Bellevue", "98008": "Bellevue",
    "98010": "Black Diamond", "98011": "Bothell", "98014": "Carnation", "98019": "Duvall", "98022": "Enumclaw",
    "98024": "Fall City", "98027": "Issaquah", "98029": "Issaquah", "98028": "Kenmore", "98030": "Kent",
    "98031": "Kent", "98032": "Kent", "98042": "Kent", "98033": "Kirkland", "98034": "Kirkland",
    "98038": "Maple Valley", "98039": "Medina", "98040": "Mercer Island", "98045": "North Bend",
    "98052": "Redmond", "98053": "Redmond", "98055": "Renton", "98056": "Renton", "98058": "Renton",
    "98059": "Renton", "98065": "Snoqualmie", "98070": "Vashon", "98072": "Woodinville", "98077": "Woodinville",
    "98074": "Sammamish", "98075": "Sammamish", "98146": "Burien", "98148": "Burien", "98166": "Burien",
    "98168": "Tukwila", "98188": "SeaTac", "98198": "Des Moines",
}
NAMED_STREETS = (
    "Rainier", "Lake City", "Aurora", "Military", "Pacific", "Valley", "Industry", "Commerce", "Harbor",
    "Airport", "Marginal", "Union", "Meridian", "Benson", "Lind", "Frager", "Andover Park", "Southcenter",
    "Kent Kangley", "Willows", "Bel Red", "Northup", "Woodinville Redmond", "Maple Valley",
)
NUMBERED_KINDS = ("St", "Ave", "Pl")
NAMED_KINDS = ("Way", "Dr", "Blvd", "Rd", "Ave")
DIRECTIONS = ("NE", "NW", "SE", "SW", "S", "N", "")


def ordinal(n: int) -> str:
    suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def city_for(zipcode: str) -> str:
    return CITY_BY_ZIP_PREFIX.get(zipcode, "Seattle")


def synth_address(rng: Random, zipcode: str) -> tuple[str, str, str]:
    """Return (street_number, street_name, city)."""
    number = str(rng.randint(100, 29999))
    if rng.random() < 0.55:
        base, kind = ordinal(rng.randint(1, 340)), rng.choice(NUMBERED_KINDS)
    else:
        base, kind = rng.choice(NAMED_STREETS), rng.choice(NAMED_KINDS)
    direction = rng.choice(DIRECTIONS)
    street = f"{base} {kind} {direction}".strip()
    return number, street, city_for(zipcode)
