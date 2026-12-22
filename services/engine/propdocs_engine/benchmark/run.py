"""Score the matchers on the hard benchmark and print (or save) the results.

    python -m propdocs_engine.benchmark.run                 # print
    python -m propdocs_engine.benchmark.run --write docs    # also save docs/BENCHMARK.md and docs/benchmark.json
    python -m propdocs_engine.benchmark.run --gate          # exit 1 when a safety limit is broken (used in CI)

Train and test never share a portfolio: the buildings, codes and addresses scored here were never seen in training.
"""

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from random import Random

from propdocs_core.constants import DocStatus
from propdocs_core.evaluation import precision_lower_bound
from propdocs_engine.benchmark.documents import BLIND, FAMILIES, LEARN, TUNE, Case, build_cases, build_portfolio
from propdocs_engine.matching.probabilistic import ProbabilisticScorer
from propdocs_engine.matching.router import route
from propdocs_engine.matching.scorer import PropertyRef, Scorer
from propdocs_engine.pipeline.train import evaluate_scorer, fit

PROPERTIES, TRAIN_SEED, TEST_SEED = 1_500, 1, 99
TRAIN_PER_FAMILY, TEST_PER_FAMILY = 60, 200
TAUGHT = (0, 5, 15, 30)  # reviewed documents per family in the organisation's own wording
LIST_SIZES = (1_000, 10_000, 100_000)
# The gate. Known wording must be perfect; unknown wording may cost automation, hardly ever a wrong filing.
MIN_BLIND_PRECISION = 0.99
Matcher = Scorer | ProbabilisticScorer


@dataclass
class Score:
    """What a matcher did with a set of documents."""

    right: int
    wrong: int
    person: int
    fileable: int  # documents that do have exactly one right answer
    by_family: dict[str, dict[str, int]]

    @property
    def precision(self) -> float:
        filed = self.right + self.wrong
        return self.right / filed if filed else 1.0

    def to_json(self) -> dict:
        """Counts first; every rate can be recomputed from them."""
        return {"filed_right": self.right, "filed_wrong": self.wrong, "to_a_person": self.person,
                "precision": round(self.precision, 4),
                "precision_at_least": precision_lower_bound(self.right, self.right + self.wrong),
                "automation": round(self.right / self.fileable, 4), "by_family": self.by_family}


def score(matcher: Matcher, cases: list[Case]) -> Score:
    """Run every case through the matcher and the live routing rules."""
    families: dict[str, Counter] = {name: Counter(right=0, wrong=0, person=0) for name in FAMILIES}
    for case in cases:
        candidates = matcher.score(case.document, 3)
        filed = route(candidates, matcher.auto_threshold).status == DocStatus.AUTO_ACCEPTED
        outcome = "person" if not filed else "right" if case.truth == {candidates[0].property_id} else "wrong"
        families[case.family][outcome] += 1
    total = sum(families.values(), Counter())
    return Score(total["right"], total["wrong"], total["person"], sum(len(c.truth) == 1 for c in cases),
                 {name: dict(counts) for name, counts in families.items()})


def train(cases: list[Case], portfolio: list[PropertyRef]) -> tuple[ProbabilisticScorer, dict]:
    """Fit and calibrate exactly as the weekly learning job does."""
    base = Scorer(portfolio, {})
    inputs = {i: case.document for i, case in enumerate(cases)}
    labels = {i: (case.truth, i % 5 == 0) for i, case in enumerate(cases)}
    matcher = ProbabilisticScorer(base, fit(base, inputs, labels))
    report = evaluate_scorer(matcher, inputs, labels)
    matcher.auto_threshold = report["recommended_threshold"]
    return matcher, report


def on(portfolio: list[PropertyRef], matcher: ProbabilisticScorer) -> ProbabilisticScorer:
    """The same trained matcher over a different organisation's properties."""
    return ProbabilisticScorer(Scorer(portfolio, {}), matcher.model, matcher.auto_threshold)


def speed(size: int) -> float:
    """Median milliseconds to match one document against a list of ``size`` properties."""
    portfolio = build_portfolio(size, 5)
    matcher, cases = Scorer(portfolio, {}), build_cases(portfolio, TUNE, 4, 5)
    Random(5).shuffle(cases)
    times = []
    for case in cases:
        started = time.perf_counter()
        matcher.score(case.document, 3)
        times.append(time.perf_counter() - started)
    return round(statistics.median(times) * 1000, 2)


def run(with_speed: bool = True) -> dict:
    """Everything the report shows, as plain data."""
    school, exam = build_portfolio(PROPERTIES, TRAIN_SEED), build_portfolio(PROPERTIES, TEST_SEED)
    lessons = build_cases(school, LEARN, TRAIN_PER_FAMILY, TRAIN_SEED)
    known, blind = (build_cases(exam, wording, TEST_PER_FAMILY, TEST_SEED) for wording in (TUNE, BLIND))
    learned, _ = train(lessons, school)
    results = {
        "documents": len(blind), "families": len(FAMILIES), "properties": PROPERTIES,
        "rules": {"known": score(Scorer(exam, {}), known).to_json(), "blind": score(Scorer(exam, {}), blind).to_json()},
        "learned": {"known": score(on(exam, learned), known).to_json(),
                    "blind": score(on(exam, learned), blind).to_json()},
        "learning_curve": [],
    }
    for per_family in TAUGHT:
        extra = build_cases(school, BLIND, per_family, TRAIN_SEED) if per_family else []
        matcher, _ = train([*lessons, *extra], school)
        outcome = score(on(exam, matcher), blind).to_json()
        outcome.pop("by_family")
        results["learning_curve"].append({"reviewed_documents": len(extra), **outcome})
    if with_speed:
        results["speed_ms"] = {str(size): speed(size) for size in LIST_SIZES}
    return results


def broken_limits(results: dict) -> list[str]:
    """Safety limits the current code does not meet."""
    problems = []
    if results["learned"]["known"]["filed_wrong"] or results["rules"]["known"]["filed_wrong"]:
        problems.append("a document with known wording was filed under the wrong property")
    for name in ("rules", "learned"):
        if results[name]["blind"]["precision"] < MIN_BLIND_PRECISION:
            problems.append(f"{name}: precision on blind wording is below {MIN_BLIND_PRECISION:.0%}")
    return problems


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def markdown(results: dict) -> str:
    """The report people read. Generated, so it cannot drift from the code."""
    def row(label: str, r: dict) -> str:
        return (f"| {label} | {r['filed_right']:,} | {r['filed_wrong']} | {r['to_a_person']:,} | "
                f"{_percent(r['automation'])} | {_percent(r['precision'])} | {_percent(r['precision_at_least'])} |")

    blind, rules = results["learned"]["blind"], results["rules"]["blind"]
    lines = [
        "# Benchmark", "",
        "Generated by `python -m propdocs_engine.benchmark.run --write docs`. Do not edit by hand.", "",
        f"{results['documents']:,} synthetic documents of {results['families']} kinds against "
        f"{results['properties']:,} properties in business parks: neighbouring buildings, consecutive codes. "
        "Nothing here was seen in training: other buildings, other addresses, and in the blind set other wording, "
        "never used to tune the matcher.", "",
        "## Results", "",
        "| Matcher and wording | Filed right | Filed wrong | To a person | Filed without a person | Precision "
        "| Precision is at least (95% confidence) |", "|---|---|---|---|---|---|---|",
        row("Rules, known wording", results["rules"]["known"]), row("**Rules, blind wording**", rules),
        row("Learned, known wording", results["learned"]["known"]), row("**Learned, blind wording**", blind), "",
        "\"Filed without a person\" is the share of documents that have exactly one right property. Rent rolls, "
        "letters and other people's buildings have none, and should always reach a person.", "",
        "## It learns an organisation's wording", "",
        "The blind row is day one. Reviewers' decisions on documents written in that wording are then added to the "
        "training data, and the same blind documents are scored again.", "",
        "| Documents reviewed | Filed without a person | Filed wrong | Precision |", "|---|---|---|---|",
        *(f"| {p['reviewed_documents']} | {_percent(p['automation'])} | {p['filed_wrong']} | "
          f"{_percent(p['precision'])} |" for p in results["learning_curve"]), "",
        "## By kind of document", "", "Learned matcher, blind wording.", "",
        "| Kind | Filed right | Filed wrong | To a person |", "|---|---|---|---|",
        *(f"| {name.replace('_', ' ')} | {c['right']} | {c['wrong']} | {c['person']} |"
          for name, c in blind["by_family"].items()), "",
    ]
    if "speed_ms" in results:
        lines += ["## Speed", "", "Rule matcher and blocking, one CPU core.", "",
                  "| Properties in the list | Median time per document |", "|---|---|",
                  *(f"| {int(n):,} | {ms} ms |" for n, ms in results["speed_ms"].items()), ""]
    lines += [
        "## What this does and does not show", "",
        "- The documents are synthetic, and the same people wrote them and the matcher. The blind set reduces that "
        "bias; it does not remove it. Real precision is measured by the spot checks in the console.",
        "- Two earlier blind sets failed badly (10% and 9% of filed documents were wrong) and led to the rules in "
        "`matching/router.py`. They are now part of the known wording.",
        "- On first contact with the current blind set, the frozen matcher filed 5 of 1,131 documents wrongly (99.6% "
        "precision). Two later safety changes, prompted by other tests, led to the figures above. So the blind set has "
        "been looked at, and a new one is due before the next large change.",
        "- When the blind set stops producing surprises, write a new one. Never tune the matcher to it.", "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Command line entry point. Returns the exit code."""
    parser = argparse.ArgumentParser(description="Score the matchers on the hard benchmark.")
    parser.add_argument("--write", type=Path, metavar="FOLDER", help="save BENCHMARK.md and benchmark.json here")
    parser.add_argument("--gate", action="store_true", help="fail when a safety limit is broken")
    args = parser.parse_args(argv)
    results = run(with_speed=not args.gate)
    print(markdown(results))
    if args.write:
        (args.write / "BENCHMARK.md").write_text(markdown(results), "utf-8")
        (args.write / "benchmark.json").write_text(json.dumps(results, indent=2) + "\n", "utf-8")
    problems = broken_limits(results) if args.gate else []
    for problem in problems:
        print(f"GATE: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
