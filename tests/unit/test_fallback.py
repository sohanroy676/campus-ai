"""The fallback ladder (ADR 0016): in person in the window, then a make-up slot, then online, then
cancel. Rules, costs, every method, and the configuration."""

import pytest
from builders import asg, at, make_activity, make_plan, make_problem, rule_ids
from pydantic import ValidationError

from smartcampus.agents.contract_net import contract_net
from smartcampus.baselines.greedy import greedy
from smartcampus.config.model import CampusConfig, apply_config, config_hash, preset
from smartcampus.coordinator.approval import Trigger, triggers
from smartcampus.coordinator.run import Method, plan_with_method
from smartcampus.domain.entities import Fault
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import FallbackOptions, RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.eval.metrics import makeup_classes, plan_fingerprint
from smartcampus.rules._shared import makeup_span, online_eligible, valid_starts
from smartcampus.rules.base import RuleId
from smartcampus.rules.validator import validate
from smartcampus.solver.objective import evaluate, online_cost, people_cost
from smartcampus.solver.solve import SolverSettings, solve

FAST = SolverSettings(stage_seconds=(5, 5, 5, 5, 5, 5))
TUESDAY = Interval(start=at(1, 8), end=at(1, 18))
MAKEUP = FallbackOptions(makeup_kinds=frozenset({"lecture"}))
ONLINE = FallbackOptions(online_kinds=frozenset({"lecture"}))
BOTH = FallbackOptions(makeup_kinds=frozenset({"lecture"}), online_kinds=frozenset({"lecture"}))


def all_rooms_closed(
    fallback: FallbackOptions | None, *, free_room: str | None = None, **activity: object
) -> RecoveryProblem:
    """act1 (a lecture, 26 people, Tue 10:00-11:00 in A1); every room except `free_room` is
    closed all Tuesday, so in-person re-planning inside the window is impossible."""
    return make_problem(
        activities=(make_activity(kind="lecture", **activity),),
        faults=tuple(
            Fault(id=f"f-{room}", room_id=room, kind="power_cut", interval=TUESDAY)
            for room in ("A1", "A2", "B1")
            if room != free_room
        ),
        fallback=fallback,
    )


# --- options and eligibility -------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["lab", "practical"])
def test_labs_and_practicals_can_never_go_online(kind: str) -> None:
    with pytest.raises(ValidationError, match="cannot go online"):
        FallbackOptions(online_kinds=frozenset({kind, "lecture"}))


def test_a_class_that_needs_equipment_cannot_go_online() -> None:
    problem = all_rooms_closed(ONLINE, required_equipment={"gpu": 1})
    assert not online_eligible(problem, problem.activity("act1"))
    plain = all_rooms_closed(ONLINE)
    assert online_eligible(plain, plain.activity("act1"))


def test_make_up_days_follow_the_window_and_stop_on_friday() -> None:
    assert makeup_span(all_rooms_closed(None)) is None
    assert makeup_span(all_rooms_closed(MAKEUP)) == Interval(start=at(2, 8), end=at(2, 18))
    three = all_rooms_closed(FallbackOptions(makeup_kinds=frozenset({"x"}), makeup_days=4))
    assert makeup_span(three) == Interval(start=at(2, 8), end=at(4, 18))  # Wed to Fri
    friday = make_problem(
        activities=(make_activity(start_min=at(4, 10)),),
        window=Interval(start=at(4, 8), end=at(4, 18)),
        plan_time_min=at(4, 8),
        fallback=MAKEUP,
    )
    assert makeup_span(friday) is None


def test_only_eligible_kinds_get_make_up_starts() -> None:
    problem = all_rooms_closed(MAKEUP)
    lecture = problem.activity("act1")
    lab = lecture.model_copy(update={"kind": "lab"})
    in_window = valid_starts(all_rooms_closed(None), lecture)
    assert valid_starts(problem, lab) == in_window
    extra = [s for s in valid_starts(problem, lecture) if s not in in_window]
    assert extra[0] == at(2, 8) and extra[-1] == at(2, 17)  # a one-hour class, whole Wednesday


# --- rules ---------------------------------------------------------------------------------------


def online(*ids: str, **rest: object) -> Plan:
    return make_plan(**rest).model_copy(update={"online": frozenset(ids)})  # type: ignore[arg-type]


def test_a_class_held_online_satisfies_every_rule() -> None:
    assert validate(all_rooms_closed(ONLINE), online("act1")) == []


def test_online_is_refused_when_not_allowed_and_counts_as_a_fate() -> None:
    assert rule_ids(validate(all_rooms_closed(None), online("act1"))) == [RuleId.R1]
    both = online("act1", cancelled=("act1",))
    messages = [v.message for v in validate(all_rooms_closed(ONLINE), both)]
    assert messages == ["activity act1 is both cancelled and online"]
    ghost = [v.message for v in validate(all_rooms_closed(ONLINE), online("act1", "zzz"))]
    assert ghost == ["activity zzz is not an affected activity"]


def test_an_online_class_keeps_its_people_busy_at_its_original_time() -> None:
    problem = make_problem(
        activities=(
            make_activity(kind="lecture"),
            make_activity(id="act2", faculty_ids=("f2",), room_id="A2", start_min=at(1, 12)),
        ),
        movable_activity_ids=frozenset({"act1", "act2"}),
        fallback=ONLINE,
    )
    clash = online("act1").model_copy(update={"assignments": (asg("act2", "A2", at(1, 10)),)})
    violations = validate(problem, clash)
    assert rule_ids(violations) == [RuleId.R6]
    assert "act1 (online) and act2" in violations[0].message
    later = online("act1").model_copy(update={"assignments": (asg("act2", "A2", at(1, 11)),)})
    assert validate(problem, later) == []  # back-to-back is fine: online has no building


def test_a_make_up_start_outside_the_make_up_days_is_refused() -> None:
    problem = all_rooms_closed(MAKEUP)
    assert validate(problem, make_plan(asg("act1", "A1", at(2, 9)))) == []
    assert rule_ids(validate(problem, make_plan(asg("act1", "A1", at(3, 9))))) == [RuleId.R1]
    assert rule_ids(validate(all_rooms_closed(None), make_plan(asg("act1", "A1", at(2, 9))))) == [
        RuleId.R1
    ]


# --- costs ---------------------------------------------------------------------------------------


def test_make_up_and_online_cost_more_than_an_in_window_change_in_stage_p() -> None:
    problem = all_rooms_closed(BOTH)
    act1 = problem.activity("act1")
    assert people_cost(problem, act1, "A2", at(1, 12)) == 26
    assert people_cost(problem, act1, "A1", at(2, 8)) == 26 * (1 + 2)
    assert online_cost(problem, act1) == 26 * (1 + 4)
    values = evaluate(problem, online("act1"))
    assert (values.cancellations, values.people_moved, values.delay) == (0, 130, 0)
    assert makeup_classes(problem, make_plan(asg("act1", "A1", at(2, 8)))) == 1


# --- the ladder, every method --------------------------------------------------------------------


def fate(problem: RecoveryProblem, plan: Plan) -> str:
    if plan.cancelled:
        return "cancel"
    if plan.online:
        return "online"
    [a] = plan.assignments
    return "makeup" if a.start_min >= problem.window.end else "in_window"


@pytest.mark.parametrize(
    ("fallback", "free_room", "expected"),
    [
        (None, None, "cancel"),
        (MAKEUP, None, "makeup"),
        (ONLINE, None, "online"),
        (BOTH, None, "makeup"),  # a make-up slot comes before online
        (BOTH, "A2", "in_window"),  # in person inside the window comes first
    ],
)
@pytest.mark.parametrize("method", list(Method), ids=lambda m: m.value)
def test_every_method_climbs_the_ladder_in_order(
    fallback: FallbackOptions | None, free_room: str | None, expected: str, method: Method
) -> None:
    problem = all_rooms_closed(fallback, free_room=free_room)
    plan = plan_with_method(problem, method, 0, FAST).plan
    assert validate(problem, plan) == []
    assert fate(problem, plan) == expected


def test_the_make_up_slot_is_the_earliest_free_one() -> None:
    plan = solve(all_rooms_closed(MAKEUP), FAST).plan
    assert plan.assignments == (asg("act1", "A1", at(2, 8)),)
    assert greedy(all_rooms_closed(MAKEUP)).assignments == (asg("act1", "A1", at(2, 8)),)


def test_contract_net_bids_online_only_after_every_room() -> None:
    assert contract_net(all_rooms_closed(ONLINE), time_limit_seconds=5).online == {"act1"}
    kept = contract_net(all_rooms_closed(ONLINE, free_room="B1"), time_limit_seconds=5)
    assert kept.online == frozenset() and kept.assignments[0].room_id == "B1"


# --- around the plan -----------------------------------------------------------------------------


def test_holding_a_class_online_needs_approval_like_a_cancellation() -> None:
    problem = all_rooms_closed(ONLINE)
    assert Trigger.CANCELLATION in triggers(problem, online("act1"))


def test_the_fingerprint_changes_only_when_something_is_online() -> None:
    plan = make_plan(asg("act1", "A2", at(1, 10)))
    assert plan_fingerprint(plan) == plan_fingerprint(
        plan.model_copy(update={"online": frozenset()})
    )
    assert plan_fingerprint(online("act1")) != plan_fingerprint(make_plan(cancelled=("act1",)))


def test_the_configuration_carries_the_ladder_and_keeps_the_v1_hash() -> None:
    v1 = preset("v1.0")
    assert config_hash(v1) == config_hash(CampusConfig(name="v1.0"))
    on = CampusConfig(name="x", fallback=BOTH)
    assert config_hash(on) != config_hash(v1)
    problem = all_rooms_closed(None)
    assert apply_config(problem, on).fallback == BOTH
    assert apply_config(problem, v1) is problem
    assert apply_config(all_rooms_closed(BOTH), v1).fallback is None  # the config decides


def test_a_re_plan_counts_an_online_class_as_moved_and_can_recover_it_again() -> None:
    from smartcampus.coordinator.replan import replan_problem
    from smartcampus.sim.state import SimState

    problem = all_rooms_closed(ONLINE)
    state = SimState(now_min=at(1, 9), faults=problem.faults, applied_plans=(online("act1"),))
    again = replan_problem(problem, state)
    assert again.prior_moves_this_week == {"c1": 1}
    assert "act1" in again.movable_activity_ids
