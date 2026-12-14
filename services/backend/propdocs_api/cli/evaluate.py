"""Score the engine against the hidden ground truth.  Usage: python -m propdocs_engine.cli.evaluate"""

import csv
import json
from collections import Counter, defaultdict

from sqlalchemy import select

from propdocs_api.services import evaluation
from propdocs_core.config import SETTINGS
from propdocs_core.db import session_scope
from propdocs_core.models import Document, MatchCandidate, Source


def main() -> None:
    truth = {}
    with SETTINGS.GROUND_TRUTH_PATH.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            truth[(row["source_dir"], row["rel_path"])] = row

    with session_scope() as session:
        roots = {s.id: s.root.replace("\\", "/").rsplit("/", 1)[-1] for s in session.scalars(select(Source))}
        tops = {c.document_id: c for c in session.scalars(select(MatchCandidate).where(MatchCandidate.rank == 1))}
        docs = session.scalars(select(Document)).all()

    status_counts = Counter(d.status for d in docs)
    by_bucket: dict[str, Counter] = defaultdict(Counter)
    band_hits: dict[str, list[bool]] = defaultdict(list)
    for doc in docs:
        row = truth[(roots[doc.source_id], doc.rel_path)]
        by_bucket[row["bucket"]][doc.status] += 1
        expected = int(row["true_property_id"]) if row["true_property_id"] else None
        top = tops.get(doc.id)
        if top is not None and expected is not None:
            band_hits[doc.status].append(top.property_id == expected)
        elif top is not None and expected is None:
            band_hits[doc.status].append(False)

    print("ROUTE COUNTS:", dict(status_counts))
    print("\nBUCKET x ROUTE:")
    for bucket, counts in sorted(by_bucket.items()):
        print(f"  {bucket:15s} {dict(counts)}")
    print("\nTOP-1 PRECISION BY ROUTE (top candidate == true property):")
    for status, hits in sorted(band_hits.items()):
        print(f"  {status:15s} {sum(hits)}/{len(hits)} = {sum(hits) / len(hits):.3f}")
    linked = [h for s, hs in band_hits.items() if s != "REJECTED" for h in hs]
    print(f"\nOVERALL top-1 accuracy on routed (non-rejected) docs: {sum(linked)}/{len(linked)}")
    with session_scope() as session:
        report = evaluation.evaluate(session)
    print(f"\nTHRESHOLD CURVE on calibration split ({report['calibration_documents']} docs):")
    for point in report["curve"][::5]:
        print(f"  t={point['threshold']:.2f} accepted={point['accepted']:3d} "
              f"precision={point['precision']:.3f} recall={point['recall']:.3f}")
    print("RECOMMENDED threshold (calibration split) for >=99% precision:", report["recommended_threshold_at_99"])
    print(f"HOLDOUT ({report['holdout_documents']} docs) at live threshold:", report["holdout_at_live"])
    print("HOLDOUT at recommended threshold:", report["holdout_at_recommended"])
    demo = json.loads(SETTINGS.DEMO_STATE_PATH.read_text())
    print("DEMO STATE:", demo)


if __name__ == "__main__":
    main()
