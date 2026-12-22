"""The learned reading of whose address it is: learns wording, abstains on wording it has not met, stays auditable."""

import json

import pytest

from propdocs_core.constants import AddressRole
from propdocs_core.evaluation import precision_lower_bound
from propdocs_engine.benchmark.documents import LEARN, TUNE, build_cases, build_portfolio
from propdocs_engine.benchmark.run import on, score, train
from propdocs_engine.matching.fellegi_sunter import FellegiSunterModel
from propdocs_engine.matching.probabilistic import ProbabilisticScorer
from propdocs_engine.matching.role_model import RoleModel, context_features
from propdocs_engine.matching.role_model import train as train_roles


@pytest.fixture(scope="module")
def learned() -> ProbabilisticScorer:
    school = build_portfolio(400, 1)
    matcher, _ = train(build_cases(school, LEARN, 45, 1), school)
    return matcher


def test_the_learned_matcher_files_more_and_nothing_wrong_on_another_portfolio(learned: ProbabilisticScorer) -> None:
    exam = build_portfolio(400, 99)
    cases = build_cases(exam, TUNE, 15, 7)
    outcome = score(on(exam, learned), cases)
    assert outcome.wrong == 0
    assert outcome.right > 1.5 * score(learned.base.__class__(exam, {}), cases).right


def test_it_tells_a_brochure_heading_from_a_letterhead(learned: ProbabilisticScorer) -> None:
    roles = learned.model.roles
    address = ["88", "commerce", "way", "ne", "wa", "98103"]
    pitch = [*address, *"class a distribution space available now for lease square feet of warehouse".split()]
    letter = ["northgate", "industrial", *address, *"dear tenant thank you for your letter about the".split()]
    assert roles.role(context_features(pitch, 0, 4)) == AddressRole.SUBJECT
    assert roles.role(context_features(letter, 2, 6)) != AddressRole.SUBJECT


def test_unfamiliar_wording_gets_no_opinion(learned: ProbabilisticScorer) -> None:
    words = "zeppelin quorum lattice 88 commerce way ne gravel sonnet turbine".split()
    features = context_features(words, 3, 7)
    assert not learned.model.roles.is_familiar(features)
    assert learned.model.roles.role(features) == AddressRole.UNLABELLED


def test_the_address_itself_is_never_a_feature() -> None:
    features = context_features("lease of 88 commerce way ne today".split(), 2, 6)
    assert not any("commerce" in f for f in features) and "before:lease" in features


def test_the_model_survives_storage_and_can_explain_itself(learned: ProbabilisticScorer) -> None:
    copy = FellegiSunterModel.from_json(json.loads(json.dumps(learned.model.to_json())))
    assert copy.version == learned.model.version and isinstance(copy.roles, RoleModel)
    known = next(iter(copy.roles.weights))
    assert copy.roles.why(["before:nothing", known]) == [known]


def test_too_few_examples_teach_nothing() -> None:
    assert train_roles([(["before:x"], True)] * 100 + [(["before:y"], False)] * 5, []) is None


def test_a_perfect_small_sample_proves_little() -> None:
    assert precision_lower_bound(59, 59) == pytest.approx(0.9505, abs=1e-3)
    assert precision_lower_bound(299, 299) >= 0.99 > precision_lower_bound(290, 290)
    assert precision_lower_bound(0, 0) == 0.0
