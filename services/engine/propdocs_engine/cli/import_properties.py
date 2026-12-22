"""Load your own master list, then let the engine match against it.

    python -m propdocs_engine.cli.import_properties buildings.csv --check          # report only, writes nothing
    python -m propdocs_engine.cli.import_properties buildings.csv
    python -m propdocs_engine.cli.import_properties buildings.csv --map property_code=AssetRef --map address=Addr1

Only a code and an address are required. Column names are recognised from common spellings.
"""

import argparse
import sys
from pathlib import Path

from propdocs_core.constants import JobKind
from propdocs_core.db import init_db, session_scope
from propdocs_core.jobs import enqueue_job
from propdocs_core.search import request_reindex
from propdocs_engine import master_list

SHOWN = 15


def _print_list(title: str, lines: list[str]) -> None:
    if lines:
        print(f"\n{title} ({len(lines)}):")
        print("\n".join(f"  {line}" for line in lines[:SHOWN]))
        if len(lines) > SHOWN:
            print(f"  ... and {len(lines) - SHOWN} more")


def main(argv: list[str] | None = None) -> int:
    """Check a file, and unless ``--check`` is given, save it and queue a matching run. Returns an exit code."""
    parser = argparse.ArgumentParser(description="Load a master list of properties from CSV.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--map", action="append", default=[], metavar="FIELD=COLUMN", help="name a column yourself")
    parser.add_argument("--check", action="store_true", help="report problems without writing anything")
    args = parser.parse_args(argv)
    try:
        report = master_list.read(args.file, dict(pair.split("=", 1) for pair in args.map))
    except (OSError, ValueError) as exc:
        print(f"cannot read {args.file}: {exc}", file=sys.stderr)
        return 2

    print("Columns:", ", ".join(f"{ours} <- {theirs}" for ours, theirs in report.columns.items()))
    if report.ignored_columns:
        print("Not used:", ", ".join(report.ignored_columns))
    formats = sorted(report.code_formats.items(), key=lambda item: -item[1])
    print("Code formats (9 = digit, A = letter):", ", ".join(f"{s} x{n}" for s, n in formats[:SHOWN]) or "none")
    _print_list("Skipped rows", report.errors)
    _print_list("Loaded with a warning", report.warnings)
    if args.check:
        print(f"\n{len(report.rows)} rows are ready to load. Nothing was written.")
        return 1 if report.errors else 0

    init_db()
    with session_scope() as session:
        master_list.save(session, report)
    request_reindex()
    job = enqueue_job(JobKind.RESOLVE)
    print(f"\nAdded {report.added}, updated {report.updated}, skipped {len(report.errors)}. "
          f"Matching job {job} is queued.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
