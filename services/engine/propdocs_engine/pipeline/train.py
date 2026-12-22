"""Stage 4 (LEARN): train a Fellegi-Sunter model, evaluate it against the live scorer, promote only if better.

Champion/challenger: the challenger is trained on the current corpus, both are scored on the same held-out
documents, and the challenger becomes active only when it automates more documents at the target precision
without losing precision. Otherwise it is kept in the registry, inactive, with its numbers, so the decision
is visible rather than silent.

Labels come from the demo's hidden ground truth when present, else from human-verified assignments: in
production every reviewer decision is a training and evaluation label.
"""

import logging
import random
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from propdocs_core.config import SETTINGS
from propdocs_core.constants import AuditAction, DocStatus
from propdocs_core.evaluation import (
    TARGET_PRECISION,
    is_holdout,
    load_truth,
    precision_lower_bound,
)
from propdocs_core.models import Assignment, AuditLog, Document, MatchModel, Source
from propdocs_engine.matching import role_model
from propdocs_engine.matching.fellegi_sunter import (
    FellegiSunterModel,
    comparison_vector,
    estimate_u,
    train_em,
    train_supervised,
)
from propdocs_engine.matching.probabilistic import ProbabilisticScorer
from propdocs_engine.matching.role_model import Example, RoleModel
from propdocs_engine.matching.router import route
from propdocs_engine.matching.scorer import DocumentInput, Scorer
from propdocs_engine.pipeline.resolve import hard_to_read

LOG = logging.getLogger(__name__)
MODEL_KIND = "FELLEGI_SUNTER"
MAX_BLOCK_SIZE = 50  # documents with no evidence fall back to the whole catalogue: not informative for EM
RANDOM_PAIRS_PER_DOC = 5
LOWEST_THRESHOLD = 1e-6  # lets the router judge the evidence alone, before a threshold is chosen
MIN_LABELLED_MATCHES = 30  # below this, fall back to unsupervised EM
TRAINABLE = (DocStatus.NEW, DocStatus.ERROR, DocStatus.SOURCE_REMOVED)
# document id -> (the properties it belongs to, is held out). Empty: a person said it belongs to none of ours.
Labels = dict[int, tuple[frozenset[int], bool]]


def _inputs(session: Session) -> dict[int, DocumentInput]:
    docs = session.scalars(select(Document).where(Document.status.not_in(TRAINABLE)))
    return {d.id: DocumentInput(d.file_name, d.folder, d.text_excerpt or "", d.doc_type, hard_to_read(d) is None)
            for d in docs}


def _as_set(property_id: int | None) -> frozenset[int]:
    return frozenset() if property_id is None else frozenset({property_id})


def _labels(session: Session) -> tuple[Labels, str]:
    folder_of = {s.id: Path(s.root).name for s in session.scalars(select(Source))}
    rows = session.execute(select(Document.id, Document.source_id, Document.rel_path)).all()
    if SETTINGS.GROUND_TRUTH_PATH.exists():
        truth = load_truth(SETTINGS.GROUND_TRUTH_PATH)
        labels = {}
        for doc_id, source_id, rel_path in rows:
            key = (folder_of.get(source_id, ""), rel_path)
            if key in truth:
                labels[doc_id] = (_as_set(truth[key]), is_holdout(key))
        return labels, "SYNTHETIC_GROUND_TRUTH"
    decided: dict[int, set[int]] = {}
    for doc_id, property_id in session.execute(
            select(Assignment.document_id, Assignment.property_id).where(Assignment.is_human_verified.is_(True))):
        decided.setdefault(doc_id, set()).add(property_id)
    # A discard is a lesson too: this looked like one of ours and was not. Without these the matcher would only ever
    # be judged on documents that do have a property, and look safer than it is.
    discarded = set(session.scalars(
        select(AuditLog.document_id).join(Document, Document.id == AuditLog.document_id)
        .where(AuditLog.action == AuditAction.HUMAN_DISCARD, Document.status == DocStatus.DISCARDED)))
    labels = {doc_id: (frozenset(decided.get(doc_id, ())), is_holdout((folder_of.get(source_id, ""), rel_path)))
              for doc_id, source_id, rel_path in rows if doc_id in decided or doc_id in discarded}
    return labels, "HUMAN_DECISIONS"


def role_examples(base: Scorer, inputs: dict[int, DocumentInput], labels: Labels) -> dict[int, list[Example]]:
    """What the labels say about each address in the training documents, by document. Held-out ones are left out."""
    found: dict[int, list[Example]] = {}
    for doc_id, (truths, held) in labels.items():
        if held or doc_id not in inputs:
            continue
        seen = base.read(inputs[doc_id])
        contexts = ((base.context(base.properties[pid], seen), pid in truths) for pid in base.block(seen))
        if examples := [(context, is_subject) for context, is_subject in contexts if context]:
            found[doc_id] = examples
    return found


def fit_roles(base: Scorer, inputs: dict[int, DocumentInput], labels: Labels, seed: int) -> RoleModel | None:
    """Learn whose address it is on two thirds of the documents and set its limits on the rest."""
    by_document = role_examples(base, inputs, labels)
    learn = [e for doc_id, examples in by_document.items() if doc_id % 3 for e in examples]
    check = [e for doc_id, examples in by_document.items() if not doc_id % 3 for e in examples]
    return role_model.train(learn, check, seed)


def fit(base: Scorer, inputs: dict[int, DocumentInput], labels: Labels | None = None,
        seed: int = SETTINGS.SEED) -> FellegiSunterModel:
    """Fit u on random pairs, then m from labelled training pairs (or EM without enough labels).
    Held-out documents are never seen here: they exist only to judge the result."""
    rng = random.Random(seed)
    labels = labels or {}
    property_ids = list(base.properties)
    blocked, randoms, matches = [], [], []
    labelled_blocked = used = 0
    for doc_id, doc in inputs.items():
        truths, held = labels.get(doc_id, (frozenset(), False))
        if held:
            continue
        candidates = base.candidates(doc)
        if len(candidates) <= MAX_BLOCK_SIZE:
            blocked.extend(comparison_vector(c.features) for c in candidates)
            used += 1
            if doc_id in labels:
                labelled_blocked += len(candidates)
                matches.extend(comparison_vector(c.features) for c in candidates if c.property_id in truths)
        sample = set(rng.sample(property_ids, min(RANDOM_PAIRS_PER_DOC, len(property_ids))))
        randoms.extend(comparison_vector(c.features) for c in base.candidates(doc, extra_ids=sample))
    u = estimate_u(randoms)
    if len(matches) >= MIN_LABELLED_MATCHES:
        model, method, iterations = train_supervised(matches, labelled_blocked, u), "SUPERVISED", 0
    else:
        (model, iterations), method = train_em(blocked, u), "EM"
    model.roles = fit_roles(base, inputs, labels, seed)
    model.trained_on = {"method": method, "documents": used, "blocked_pairs": len(blocked),
                        "labelled_matches": len(matches), "random_pairs": len(randoms),
                        "em_iterations": iterations, "seed": seed,
                        "role_examples": model.roles.trained_on.get("examples", 0) if model.roles else 0}
    return model


def _decision(scorer, doc: DocumentInput) -> tuple[float, int | None]:  # noqa: ANN001  (either scorer)
    """(score, property) as the live router would treat it: 0 when a person must decide whatever the score."""
    best = scorer.score(doc, SETTINGS.TOP_K_CANDIDATES)
    if not best:
        return 0.0, None
    allowed = doc.readable and route(best, auto_threshold=LOWEST_THRESHOLD).status == DocStatus.AUTO_ACCEPTED
    return (best[0].score if allowed else 0.0), best[0].property_id


def calibrate(scored: list[tuple[float, bool]], target: float = TARGET_PRECISION) -> float | None:
    """The lowest threshold whose precision on these predictions meets the target.

    Scans the observed scores rather than a fixed grid, because match probabilities pile up just below 1.0
    where a 0.01 grid cannot tell 0.991 from 0.9999."""
    ranked = sorted(scored, key=lambda item: item[0], reverse=True)
    best, correct = None, 0
    for i, (score, ok) in enumerate(ranked, start=1):
        correct += ok
        if score <= 0:
            break  # held back for a person: no threshold reaches these
        next_score = ranked[i][0] if i < len(ranked) else None
        if next_score == score:
            continue  # thresholds sit between distinct scores
        if correct / i >= target:
            best = score
    return best


def _at(scored: list[tuple[float, bool]], threshold: float, linkable: int) -> dict:
    accepted = [ok for score, ok in scored if score >= threshold]
    return {"threshold": threshold, "accepted": len(accepted),
            "precision": round(sum(accepted) / len(accepted), 4) if accepted else 1.0,
            "precision_at_least": precision_lower_bound(sum(accepted), len(accepted)),
            "recall": round(sum(accepted) / linkable, 4) if linkable else 0.0}


def evaluate_scorer(scorer, inputs: dict[int, DocumentInput], labels: Labels,  # noqa: ANN001
                    live_threshold: float | None = None) -> dict:
    """Calibrate a threshold on the non-held-out labels, then report it on the held-out ones.

    Every document goes through the live routing rules, so "recall" is the share really filed without a person.
    The live matcher is judged at the threshold it runs with, a challenger at the one it would go live with."""
    calibration, holdout = [], []
    linkable = 0
    for doc_id, (truths, held) in labels.items():
        if doc_id not in inputs:
            continue
        score, predicted = _decision(scorer, inputs[doc_id])
        (holdout if held else calibration).append((score, truths == {predicted}))
        linkable += held and len(truths) == 1
    recommended = calibrate(calibration)
    threshold = live_threshold if live_threshold is not None else recommended
    at = _at(holdout, threshold, linkable) if holdout and threshold is not None else None
    return {"version": scorer.version, "recommended_threshold": recommended, "threshold": threshold,
            "holdout": at,
            "calibration_documents": len(calibration), "holdout_documents": len(holdout)}


def _beats(challenger: dict, champion: dict) -> bool:
    ch, cp = challenger.get("holdout"), champion.get("holdout")
    if ch is None:
        return False
    if cp is None:
        return ch["precision"] >= TARGET_PRECISION
    return ch["precision"] >= min(cp["precision"], TARGET_PRECISION) and ch["recall"] > cp["recall"]


def active_model(session: Session) -> MatchModel | None:
    """The registry row in use, if any; with none active the rule scorer decides."""
    return session.scalar(select(MatchModel).where(MatchModel.is_active.is_(True)))


def activate(session: Session, version: str | None) -> None:
    """Make one model active, or none (back to the rule scorer). Exactly one scorer is ever live."""
    session.execute(update(MatchModel).values(is_active=False))
    if version is not None:
        session.execute(update(MatchModel).where(MatchModel.version == version).values(is_active=True))
    session.commit()


def train_and_maybe_promote(session: Session, base: Scorer, actor: str, promote: bool = True) -> dict:
    """Train a challenger, evaluate it against the live scorer and record both. Returns a summary."""
    inputs = _inputs(session)
    labels, label_source = _labels(session)
    model = fit(base, inputs, labels)
    challenger = ProbabilisticScorer(base, model)
    current = active_model(session)
    champion = ProbabilisticScorer(base, FellegiSunterModel.from_json(current.params)) if current else base
    live = SETTINGS.AUTO_ACCEPT_THRESHOLD
    if current:
        live = ((current.metrics or {}).get("challenger") or {}).get("recommended_threshold") or live
    metrics = {"label_source": label_source, "challenger": evaluate_scorer(challenger, inputs, labels),
               "champion": evaluate_scorer(champion, inputs, labels, live)}
    better = _beats(metrics["challenger"], metrics["champion"])
    metrics["promoted"] = bool(promote and better)
    row = session.scalar(select(MatchModel).where(MatchModel.version == model.version))
    if row is None:
        row = MatchModel(version=model.version, kind=MODEL_KIND, params=model.to_json(), trained_by=actor)
        session.add(row)
    row.metrics = metrics
    session.commit()
    if metrics["promoted"]:
        activate(session, model.version)
    LOG.info("trained %s: challenger %s, champion %s, promoted=%s", model.version,
             metrics["challenger"]["holdout"], metrics["champion"]["holdout"], metrics["promoted"])
    return {"version": model.version, **metrics}
