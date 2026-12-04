"""Priority tiers and term fairness (ADR 0015): objective terms, config resolution, the methods."""

from dataclasses import astuple

import pytest
from builders import asg, at, evolve, make_activity, make_plan, make_problem
from pydantic import ValidationError

from smartcampus.agents.contract_net import contract_net
from smartcampus.baselines.greedy import greedy
from smartcampus.config.model import (
    CampusConfig,
    PriorityOverride,
    PriorityPolicy,
    apply_config,
    config_hash,
    preset,
)
from smartcampus.coordinator.run import Method, plan_with_method
from smartcampus.domain.entities import Cohort, Fault
from smartcampus.domain.problem import ObjectiveOptions, RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.eval.metrics import cancelled_by_tier
from smartcampus.solver.objective import evaluate, handling_order, people_cost
from smartcampus.solver.solve import SolverSettings, solve

FAST = SolverSettings(stage_seconds=(5, 5, 5, 5, 5, 5))
TUE_10 = at(1, 10)
WINDOW = Interval(start=TUE_10, end=at(1, 11))
PRIORITY = {"cancel_weights": (1, 3, 10), "people_multipliers": (1, 2, 3)}


def one_room_for_two(tiers: dict[str, int] | None = None, **options: object) -> RecoveryProblem:
    """act1 (c1: 26 people, A1) and act2 (c2: 21 people, B1) both Tue 10:00-11:00; A1 and B1 are
    closed, so only A2 is left and only one of the two can be held."""
    objective = (
        None if tiers is None else ObjectiveOptions(priority_tiers=tiers, **{**PRIORITY, **options})  # type: ignore[arg-type]
    )
    return make_problem(
        activities=(
            make_activity(),
            make_activity(id="act2", cohort_id="c2", faculty_ids=("f2",), room_id="B1"),
        ),
        movable_activity_ids=frozenset({"act1", "act2"}),
        window=WINDOW,
        faults=(
            Fault(id="f-a1", room_id="A1", kind="ac", interval=WINDOW),
            Fault(id="f-b1", room_id="B1", kind="ac", interval=WINDOW),
        ),
        objective=objective,
    )


# --- options -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "weights",
    [(1, 1), (2, 2, 2), (1, 3, 2), (1, 3, 101), (1, 1, 1, 1)],
)
def test_cancel_weights_must_be_one_per_tier_start_at_one_rise_and_stay_bounded(
    weights: tuple[int, ...],
) -> None:
    with pytest.raises(ValidationError, match="cancel_weights"):
        ObjectiveOptions(cancel_weights=weights)


def test_people_multipliers_are_bounded_by_five() -> None:
    with pytest.raises(ValidationError, match="people_multipliers"):
        ObjectiveOptions(people_multipliers=(1, 2, 6))


@pytest.mark.parametrize("tier", [0, 3, -1])
def test_a_resolved_tier_is_1_or_2(tier: int) -> None:
    with pytest.raises(ValidationError, match="tier"):
        ObjectiveOptions(priority_tiers={"act1": tier})


def test_tiers_without_weights_or_weights_without_tiers_leave_priority_off() -> None:
    assert not ObjectiveOptions(priority_tiers={"act1": 2}).active
    assert not ObjectiveOptions(cancel_weights=(1, 3, 10)).active
    assert ObjectiveOptions(priority_tiers={"act1": 2}, cancel_weights=(1, 3, 10)).active


def test_a_tier_for_an_unknown_class_is_refused() -> None:
    with pytest.raises(ValidationError, match="unknown activity"):
        make_problem(objective=ObjectiveOptions(priority_tiers={"nope": 1}, **PRIORITY))  # type: ignore[arg-type]


# --- objective ---------------------------------------------------------------------------------


def test_cancellation_counts_with_its_tier_weight() -> None:
    problem = one_room_for_two({"act1": 1, "act2": 2})
    both = make_plan(cancelled=("act1", "act2"))
    assert evaluate(problem, both).cancellations == 3 + 10
    assert cancelled_by_tier(problem, both) == [0, 1, 1]


def test_people_cost_is_multiplied_by_the_tier() -> None:
    plain = one_room_for_two()
    high = one_room_for_two({"act1": 2})
    act1 = plain.activity("act1")
    assert people_cost(plain, act1, "A2", TUE_10) == 26
    assert people_cost(high, act1, "A2", TUE_10) == 26 * 3


def test_with_priority_off_the_values_are_v1() -> None:
    plan = make_plan(asg("act1", "A2", TUE_10), cancelled=("act2",))
    flat = one_room_for_two({"act1": 2}, cancel_weights=(1, 1, 1), people_multipliers=(1, 1, 1))
    assert astuple(evaluate(flat, plan)) == astuple(evaluate(one_room_for_two(), plan))
    assert cancelled_by_tier(one_room_for_two(), plan) == []


@pytest.mark.parametrize(
    ("term", "week", "extra"),
    [(0, 0, 0), (1, 0, 1), (2, 1, 3), (5, 0, 3), (0, 4, 3)],  # capped at 3 earlier moves
)
def test_fairness_adds_per_person_cost_for_each_earlier_move_this_term(
    term: int, week: int, extra: int
) -> None:
    problem = evolve(
        make_problem(objective=ObjectiveOptions(fairness_per_person=2, fairness_cap=3)),
        prior_moves_this_term={"c1": term} if term else {},
        prior_moves_this_week={"c1": week} if week else {},
    )
    assert people_cost(problem, problem.activity("act1"), "A2", TUE_10) == 26 + 26 * 2 * extra


def test_an_unchanged_class_costs_nothing_whatever_its_history_or_tier() -> None:
    problem = evolve(
        one_room_for_two({"act1": 2}, fairness_per_person=5), prior_moves_this_term={"c1": 3}
    )
    assert people_cost(problem, problem.activity("act1"), "A1", TUE_10) == 0


def test_negative_term_history_is_refused() -> None:
    with pytest.raises(ValidationError, match="negative"):
        make_problem(prior_moves_this_term={"c1": -1})


# --- methods -----------------------------------------------------------------------------------


def test_without_priority_every_method_keeps_the_cheaper_class() -> None:
    problem = one_room_for_two()
    assert solve(problem, FAST).plan.cancelled == {"act1"}
    assert greedy(problem).cancelled == {"act2"}  # takes act1 first (same start, id order)


@pytest.mark.parametrize("tiers", [{"act1": 1}, {"act1": 2}, {"act1": 2, "act2": 1}])
def test_every_method_keeps_the_higher_priority_class(tiers: dict[str, int]) -> None:
    problem = one_room_for_two(tiers)
    assert solve(problem, FAST).plan.cancelled == {"act2"}
    assert greedy(problem).cancelled == {"act2"}
    assert contract_net(problem, time_limit_seconds=10).cancelled == {"act2"}
    for method in Method:
        assert plan_with_method(problem, method, 0, FAST).plan.cancelled == {"act2"}, method


def test_one_at_a_time_methods_take_higher_tiers_first() -> None:
    problem = one_room_for_two({"act2": 1})
    assert [a.id for a in handling_order(problem)] == ["act2", "act1"]
    assert [a.id for a in handling_order(one_room_for_two())] == ["act1", "act2"]


# --- configuration -----------------------------------------------------------------------------


def kinds_and_years() -> RecoveryProblem:
    return make_problem(
        cohorts=(Cohort(id="c1", size=25, year=4), Cohort(id="c2", size=20, year=1)),
        activities=(
            make_activity(kind="lecture"),
            make_activity(id="lab2", cohort_id="c2", faculty_ids=("f2",), kind="lab"),
            make_activity(id="test2", cohort_id="c2", faculty_ids=("f2",), kind="internal_test"),
            make_activity(id="none2", cohort_id="c2", faculty_ids=("f2",)),
        ),
    )


def test_a_class_gets_the_higher_of_its_kind_and_year_tier_unless_overridden() -> None:
    policy = PriorityPolicy(by_kind={"lab": 1, "internal_test": 2}, by_year={4: 1})
    assert policy.tiers_for(kinds_and_years()) == {"act1": 1, "lab2": 1, "test2": 2}
    overridden = PriorityPolicy(
        by_kind={"lab": 1, "internal_test": 2},
        by_year={4: 1},
        overrides=(
            PriorityOverride(activity_id="act1", tier=0, by="officer", reason="guest lecture"),
            PriorityOverride(activity_id="none2", tier=2, by="officer", reason="viva"),
            PriorityOverride(activity_id="gone", tier=2, by="officer", reason="not this week"),
        ),
    )
    assert overridden.tiers_for(kinds_and_years()) == {"lab2": 1, "test2": 2, "none2": 2}


def test_overrides_need_who_and_why_and_one_per_class() -> None:
    with pytest.raises(ValidationError):
        PriorityOverride(activity_id="a", tier=1, by="", reason="x")
    with pytest.raises(ValidationError, match="more than one"):
        PriorityPolicy(
            overrides=(
                PriorityOverride(activity_id="a", tier=1, by="o", reason="x"),
                PriorityOverride(activity_id="a", tier=2, by="o", reason="y"),
            )
        )
    with pytest.raises(ValidationError, match="tier"):
        PriorityPolicy(by_kind={"lab": 3})


def test_priority_settings_belong_in_their_own_section() -> None:
    with pytest.raises(ValidationError, match=r"\[priority\]"):
        CampusConfig(name="x", objective=ObjectiveOptions(cancel_weights=(1, 2, 3)))


def test_applying_a_priority_config_resolves_tiers_into_the_objective() -> None:
    applied = apply_config(kinds_and_years(), preset("standard"))
    assert applied.objective is not None
    assert applied.objective.priority_tiers == {"act1": 1, "lab2": 1, "test2": 2}
    assert applied.objective.cancel_weights == (1, 3, 10)
    assert applied.objective.fairness_per_person == 1


def test_the_v1_hash_ignores_new_settings_only_while_they_are_off() -> None:
    v1 = preset("v1.0")
    assert config_hash(v1) == config_hash(CampusConfig(name="v1.0"))
    changed = v1.model_copy(update={"priority": PriorityPolicy(by_kind={"lab": 1})})
    assert config_hash(changed) != config_hash(v1)
    fair = v1.model_copy(update={"objective": ObjectiveOptions(fairness_per_person=1)})
    assert config_hash(fair) != config_hash(v1)
