"""The "what it cost" card counts what a plan changes, unweighted."""

from builders import asg, at, evolve, make_activity, make_problem

from smartcampus.domain.plan import EquipmentMove, Plan
from smartcampus.domain.problem import FallbackOptions, RecoveryProblem
from smartcampus.reporting.cost_card import cost_card, format_cost_card

TWO = (
    make_activity(),  # c1 (25) + f1, Tue 10:00 in A1
    make_activity(id="act2", cohort_id="c2", faculty_ids=("f2",), start_min=at(1, 14)),
)


def problem() -> RecoveryProblem:
    return make_problem(activities=TWO, movable_activity_ids=frozenset({"act1", "act2"}))


def test_an_empty_change_costs_nothing() -> None:
    plan = Plan(based_on_version=0, assignments=(asg("act1", "A1", at(1, 10)),))
    card = cost_card(problem(), plan)
    assert card.changed == 0 and card.people == 0 and card.cohorts == 0
    assert card.shortest_notice_min is None
    assert format_cost_card(card)[2].endswith("shortest notice -")


def test_room_time_building_and_people_are_counted_once_per_class() -> None:
    plan = Plan(
        based_on_version=0,
        assignments=(
            asg("act1", "B1", at(1, 10)),  # room, building
            asg("act2", "A1", at(1, 15)),  # time
        ),
        moves=(EquipmentMove(pool_id="p", activity_id="act2", units=3, start_min=0, end_min=30),),
    )
    card = cost_card(problem(), plan)
    assert (card.moved_room, card.moved_time, card.makeup) == (1, 1, 0)
    assert card.cross_building == 1
    assert card.people == 26 + 21 and card.cohorts == 2
    assert card.equipment_units == 3
    assert card.shortest_notice_min == at(1, 10) - at(1, 8)


def test_cancelled_online_and_makeup_are_their_own_columns() -> None:
    base = evolve(problem(), fallback=FallbackOptions(makeup_kinds=frozenset({"lecture"})))
    makeup_start = base.window.end + 60
    plan = Plan(
        based_on_version=0,
        assignments=(asg("act2", "A2", makeup_start),),
        cancelled=frozenset({"act1"}),
    )
    card = cost_card(base, plan)
    assert (card.makeup, card.cancelled, card.online, card.changed) == (1, 1, 0, 2)
    # notice runs to the earliest start a change touches: act1's original start
    assert card.shortest_notice_min == at(1, 10) - at(1, 8)


def test_a_fixed_class_listed_in_the_plan_is_not_counted() -> None:
    p = make_problem(activities=TWO)  # only act1 movable
    plan = Plan(
        based_on_version=0,
        assignments=(asg("act2", "B1", at(1, 14)),),
    )
    assert cost_card(p, plan).changed == 0
