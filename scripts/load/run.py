"""Constant traffic of website visitors, and what it met. Run it against an installation that is yours.

    python scripts/load/run.py http://localhost:8080 --seconds 60 --users 20

Every visitor asks for the next thing as soon as the last one answered, so requests per second is what the installation
can do and not what was asked of it. All of it comes from one address: set PDR_PUBLIC_REQUESTS_PER_MINUTE=0 first,
or most answers are 429, which is that limit working. Exit code 1 when anything failed."""

import argparse
import asyncio
import random
import sys
import time
from collections import Counter, defaultdict

import httpx

WORDS = ("oak", "maple", "cedar", "pine", "lake", "hill", "park", "river", "sunset", "union")


def ask(highest_id: int) -> tuple[str, str]:
    """One thing a visitor does: a name for the report, and an address."""
    kind = random.choices(("front page", "filters", "browse", "search", "building"), (10, 10, 30, 25, 25))[0]
    return kind, {
        "front page": "/",
        "filters": "/api/listings/facets",
        "browse": f"/api/listings/properties?has_docs=true&page_size=24&page={random.randint(1, 40)}",
        "search": f"/api/listings/properties?q={random.choice(WORDS)}+{random.randrange(200)}&page_size=24",
        "building": f"/api/listings/properties/{random.randint(1, highest_id)}",
    }[kind]


async def visitor(client: httpx.AsyncClient, until: float, highest_id: int, times: dict, failed: Counter) -> None:
    while time.monotonic() < until:
        kind, path = ask(highest_id)
        started = time.perf_counter()
        try:
            status = (await client.get(path)).status_code
        except httpx.HTTPError as exc:
            failed[type(exc).__name__] += 1
            continue
        if status >= 500 or status == 429:
            failed[status] += 1
        times[kind].append(time.perf_counter() - started)  # a building that is not listed answers 404, and is counted


def line(name: str, values: list[float], seconds: float) -> str:
    """One row of the report."""
    ordered = sorted(values)
    at = [ordered[min(len(ordered) - 1, int(len(ordered) * p))] * 1000 for p in (0.5, 0.95, 0.99)]
    return f"{name:<11}{len(values):>8}{len(values) / seconds:>8.0f}/s" + "".join(f"{ms:>9.0f} ms" for ms in at)


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url")
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--highest-id", type=int, default=300, help="buildings are picked from 1 to this")
    parser.add_argument("--insecure", action="store_true", help="accept a home-made certificate")
    asked = parser.parse_args()
    times: dict[str, list[float]] = defaultdict(list)
    failed: Counter = Counter()
    limits = httpx.Limits(max_connections=asked.users)
    async with httpx.AsyncClient(base_url=asked.url, timeout=30, limits=limits, verify=not asked.insecure) as client:
        until = time.monotonic() + asked.seconds
        await asyncio.gather(*(visitor(client, until, asked.highest_id, times, failed) for _ in range(asked.users)))
    print(f"{'':<11}{'answers':>8}{'rate':>10}{'half':>12}{'95%':>12}{'99%':>12}")
    for kind in sorted(times):
        print(line(kind, times[kind], asked.seconds))
    print(line("all", [t for values in times.values() for t in values], asked.seconds))
    print("failed:", dict(failed) or "none")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
