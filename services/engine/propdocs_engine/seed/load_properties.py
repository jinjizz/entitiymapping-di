"""Real property base: sample the King County sales file (Kaggle, CC0) into a property master."""

from dataclasses import dataclass
from pathlib import Path
from random import Random

import pandas as pd

from propdocs_engine.seed.address_synth import synth_address

MIN_BEDROOMS, MAX_BEDROOMS = 1, 10
PRESAMPLED_SUFFIX = "_sample.csv"
BUNDLED_SAMPLE = Path(__file__).resolve().parent / "data" / "kc_house_sample.csv"


@dataclass
class SeedProperty:
    pin: str
    property_code: str
    street_number: str
    street_name: str
    city: str
    zipcode: str
    building_sqft: int
    lot_sqft: int
    year_built: int
    condition: int
    grade: int
    lat: float
    long: float


def sample_rows(csv_path: Path | None, count: int, seed: int) -> pd.DataFrame:
    """The deterministic property sample. A pre-sampled file (the bundled one) is used as-is.

    Args:
        csv_path: The King County CSV, or None for the sample bundled with the engine.
        count: How many properties to sample.
        seed: Random seed; the same seed always yields the same properties.
    """
    csv_path = csv_path or BUNDLED_SAMPLE
    if not csv_path.exists():
        raise FileNotFoundError(
            f"property data not found at {csv_path}. Leave PDR_KC_DATA_PATH unset for the bundled sample or the full "
            "file from kaggle.com/datasets/harlfoxem/housesalesprediction via PDR_KC_DATA_PATH."
        )
    frame = pd.read_csv(csv_path, dtype={"id": str, "zipcode": str})
    if csv_path.name.endswith(PRESAMPLED_SUFFIX):
        return frame.head(count).reset_index(drop=True)
    frame = frame.sort_values("date").drop_duplicates("id", keep="last")
    frame = frame[frame["bedrooms"].between(MIN_BEDROOMS, MAX_BEDROOMS)]
    return frame.sample(n=count, random_state=seed).reset_index(drop=True)


def load_properties(csv_path: Path | None, count: int, seed: int) -> list[SeedProperty]:
    sample = sample_rows(csv_path, count, seed)

    rng = Random(seed)
    used_codes: set[str] = set()
    used_addresses: set[tuple[str, str]] = set()
    out: list[SeedProperty] = []
    for row in sample.itertuples(index=False):
        pin = str(row.id).zfill(10)
        code = f"{row.zipcode}-{pin[-6:]}"
        if code in used_codes:
            continue
        number, street, city = synth_address(rng, row.zipcode)
        while (number, street) in used_addresses:
            number, street, city = synth_address(rng, row.zipcode)
        used_codes.add(code)
        used_addresses.add((number, street))
        out.append(
            SeedProperty(
                pin=pin, property_code=code, street_number=number, street_name=street, city=city,
                zipcode=row.zipcode, building_sqft=int(row.sqft_living), lot_sqft=int(row.sqft_lot),
                year_built=int(row.yr_built), condition=int(row.condition), grade=int(row.grade),
                lat=float(row.lat), long=float(row.long),
            )
        )
    return out
