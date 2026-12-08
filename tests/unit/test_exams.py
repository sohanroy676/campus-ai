"""Exams as movable classes (Phase 4, ADR 0019): seating, invigilators, the same-day limit,
"who controls it" (time-fixed exams) and strict approval."""

import pytest
from builders import asg, at, make_activity, make_plan, make_problem, rule_ids
from pydantic import ValidationError

from smartcampus.config.model import (
    ApprovalPolicy,
    CampusConfig,
    ExamKind,
    ExamPolicy,
    apply_config,
    config_hash,
    preset,
)
from smartcampus.coordinator.approval import Trigger, triggers
from smartcampus.coordinator.run import Method, plan_with_method
from smartcampus.domain.entities import Cohort, Fault
from smartcampus.domain.problem import ExamInfo, ExamOptions, FallbackOptions, RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.rules._shared import online_eligible, required_seats, valid_starts
from smartcampus.rules.base import RuleId
from smartcampus.rules.validator import validate
from smartcampus.rules.variables import build_variables
from smartcampus.solver.solve import SolverSettings, solve

FAST = SolverSettings(stage_seconds=(5, 5, 5, 5, 5, 5))
TUE_10_11 = Interval(start=at(1, 10), end=at(1, 11))


def exam(**fields: object) -> ExamInfo:
    return ExamInfo(**{"exam_type": "internal", **fields})  # type: ignore[arg-type]


def exam_problem(
    info: ExamInfo, *, others: tuple[object, ...] = (), **fields: object
) -> RecoveryProblem:
    """act1 (cohort c1, 25 people) is an exam Tue 10:00-11:00 in A1, which closes then."""
    classes = {"act1": info}
    for other in others:
        classes[other.id] = info  # type: ignore[attr-defined]
    return make_problem(
        activities=(make_activity(kind="internal_test"), *others),
        faults=(Fault(id="ac", room_id="A1", kind="ac", interval=TUE_10_11),),
        exams=ExamOptions(classes=classes, **fields),  # type: ignore[arg-type]
    )


# --- data -----------------------------------------------------------------------------------------


def test_exams_must_name_known_classes_and_have_at_least_one() -> None:
    with pytest.raises(ValidationError, match="exams names an unknown activity"):
        make_problem(exams=ExamOptions(classes={"ghost": exam()}))
    with pytest.raises(ValidationError):
        ExamOptions(classes={})


def test_a_problem_without_exams_builds_no_r9_literal() -> None:
    assert RuleId.R9 not in build_variables(make_problem()).rule_lit
    assert RuleId.R9 in build_variables(exam_problem(exam())).rule_lit


# --- seating (R3) --------------------------------------------------------------------------------


def test_alternate_seating_doubles_the_seats_an_exam_needs() -> None:
    problem = exam_problem(exam(seats_per_student=2))
    act = problem.activity("act1")
    assert required_seats(problem, act) == 50
    plan = make_plan(asg("act1", "B1", at(1, 10)))  # B1 seats 40
    (violation,) = validate(problem, plan)
    assert violation.rule is RuleId.R3
    assert violation.message == "room B1 seats 40 but exam act1 needs 50"
    assert validate(problem, make_plan(asg("act1", "A2", at(1, 10)))) == []  # A2 seats 60


# --- who controls it (R1) ------------------------------------------------------------------------


def test_a_time_fixed_exam_may_change_room_but_not_time() -> None:
    problem = exam_problem(exam(exam_type="university", time_fixed=True))
    assert valid_starts(problem, problem.activity("act1")) == [at(1, 10)]
    assert rule_ids(validate(problem, make_plan(asg("act1", "A2", at(1, 11))))) == [RuleId.R1]
    for method in Method:
        plan = plan_with_method(problem, method, 0, FAST).plan
        assert validate(problem, plan) == [], method
        assert plan.assignments == (asg("act1", "A2", at(1, 10)),), method


def test_a_time_fixed_exam_with_no_room_at_its_time_is_cancelled_not_moved() -> None:
    fault = Fault(id="all", room_id="A2", kind="ac", interval=TUE_10_11)
    fault_b = Fault(id="b", room_id="B1", kind="ac", interval=TUE_10_11)
    base = exam_problem(exam(time_fixed=True))
    problem = base.model_copy(update={"faults": (*base.faults, fault, fault_b)})
    plan = solve(problem, FAST).plan
    assert plan.cancelled == frozenset({"act1"})
    assert Trigger.EXAM_CHANGE in triggers(problem, plan)


def test_an_exam_is_never_held_online() -> None:
    problem = exam_problem(exam()).model_copy(
        update={"fallback": FallbackOptions(online_kinds=frozenset({"internal_test"}))}
    )
    assert not online_eligible(problem, problem.activity("act1"))


# --- same-day limit and invigilators (R9) --------------------------------------------------------


def r9(problem: RecoveryProblem, plan: object) -> list[object]:
    return [v for v in validate(problem, plan) if v.rule is RuleId.R9]  # type: ignore[arg-type]


def c1_exam(id: str, start_min: int) -> object:
    return make_activity(
        id=id, cohort_id="c1", faculty_ids=("f2",), room_id="B1", start_min=start_min
    )


def test_a_cohort_sits_at_most_the_daily_limit_of_exams() -> None:
    wednesday = c1_exam("ex2", at(2, 14))
    problem = exam_problem(exam(), others=(wednesday,), max_per_cohort_day=1)
    # Moving act1 to Wednesday puts two of c1's exams on one day.
    # (The window is Tuesday only, so R1 refuses the move as well; R9 is checked on its own.)
    plan = make_plan(asg("act1", "A2", at(2, 10)))
    (violation,) = r9(problem, plan)
    assert violation.message == "cohort c1 sits 2 exams on day 2, at most 1 allowed"
    assert violation.activity_ids == ("act1", "ex2")
    assert validate(problem, make_plan(asg("act1", "A2", at(1, 10)))) == []
    relaxed = exam_problem(exam(), others=(wednesday,), max_per_cohort_day=2)
    assert r9(relaxed, plan) == []
    solved = solve(problem, FAST).plan
    assert validate(problem, solved) == [] and not solved.cancelled


def test_a_day_the_timetable_already_fills_past_the_limit_keeps_its_count() -> None:
    # Limit 1, but the timetable already gives c1 two exams on Tuesday (act1, ex2) and two on
    # Wednesday (ex3, ex4): both days keep two, and the timetable stays solvable.
    others = (c1_exam("ex2", at(1, 14)), c1_exam("ex3", at(2, 10)), c1_exam("ex4", at(2, 14)))
    problem = exam_problem(exam(), others=others, max_per_cohort_day=1)
    assert validate(problem, make_plan(asg("act1", "A2", at(1, 10)))) == []
    plan = solve(problem, FAST).plan
    assert validate(problem, plan) == [] and not plan.cancelled
    # A plan may not add an exam to such a day.
    (violation,) = r9(problem, make_plan(asg("act1", "A2", at(2, 16))))
    assert violation.message == "cohort c1 sits 3 exams on day 2, at most 2 allowed"


def test_exams_at_once_need_no_more_invigilators_than_available() -> None:
    other = make_activity(
        id="ex2", cohort_id="c2", faculty_ids=("f2",), room_id="B1", start_min=at(1, 10)
    )
    problem = exam_problem(exam(invigilators=2), others=(other,), invigilators_available=3)
    clash = make_plan(asg("act1", "A2", at(1, 10)))
    (violation,) = validate(problem, clash)
    assert violation.rule is RuleId.R9
    assert "need 4 invigilators at once, 3 available" in violation.message
    assert validate(problem, make_plan(asg("act1", "A2", at(1, 11)))) == []
    plan = solve(problem, FAST).plan
    assert validate(problem, plan) == [] and not plan.cancelled
    start = plan.assignments[0].start_min
    assert start + 60 <= at(1, 10) or start >= at(1, 11)  # not beside ex2


@pytest.mark.parametrize("method", list(Method), ids=lambda m: m.value)
def test_every_method_respects_the_exam_rules(method: Method) -> None:
    other = make_activity(
        id="ex2", cohort_id="c2", faculty_ids=("f2",), room_id="B1", start_min=at(1, 10)
    )
    problem = exam_problem(
        exam(seats_per_student=2, invigilators=1), others=(other,), invigilators_available=1
    )
    plan = plan_with_method(problem, method, 0, FAST).plan
    assert validate(problem, plan) == []


# --- approval ------------------------------------------------------------------------------------


def test_any_change_to_an_exam_needs_approval_unless_turned_off() -> None:
    problem = exam_problem(exam())
    moved = make_plan(asg("act1", "A2", at(1, 10)))
    assert Trigger.EXAM_CHANGE in triggers(problem, moved)
    assert Trigger.EXAM_CHANGE not in triggers(problem, moved, ApprovalPolicy(exam_changes=False))
    unchanged = make_problem(exams=ExamOptions(classes={"act1": exam()}))
    kept = make_plan(asg("act1", "A1", at(1, 10)))
    assert Trigger.EXAM_CHANGE not in triggers(unchanged, kept)


# --- configuration -------------------------------------------------------------------------------


def test_the_configuration_resolves_exams_by_kind_and_university_exams_keep_their_time() -> None:
    policy = ExamPolicy(
        kinds={
            "internal_test": ExamKind(students_per_invigilator=10),
            "sem_end": ExamKind(exam_type="university", seats_per_student=2),
        },
        invigilators_available=4,
    )
    problem = make_problem(
        cohorts=(Cohort(id="c1", size=25), Cohort(id="c2", size=20)),
        activities=(
            make_activity(kind="internal_test"),
            make_activity(
                id="se",
                cohort_id="c2",
                faculty_ids=("f2",),
                kind="sem_end",
                room_id="A2",
                start_min=at(1, 14),
            ),
            make_activity(id="lec", faculty_ids=("f2",), kind="lecture", start_min=at(1, 16)),
        ),
    )
    applied = apply_config(problem, CampusConfig(name="exams", exams=policy))
    assert applied.exams is not None
    assert applied.exams.classes == {
        "act1": ExamInfo(exam_type="internal", invigilators=3),  # 25 students / 10, rounded up
        "se": ExamInfo(
            exam_type="university", seats_per_student=2, invigilators=1, time_fixed=True
        ),
    }
    assert applied.exams.invigilators_available == 4
    assert apply_config(problem, CampusConfig(name="none")).exams is None


def test_the_v1_preset_hash_ignores_the_default_exam_settings() -> None:
    v1 = preset("v1.0")
    assert config_hash(v1) == config_hash(v1.model_copy(update={"exams": ExamPolicy()}))
    with_exams = v1.model_copy(update={"exams": ExamPolicy(kinds={"x": ExamKind()})})
    assert config_hash(with_exams) != config_hash(v1)


def test_the_india_preset_turns_on_saturday_make_up_and_exams_on_a_v2_instance() -> None:
    from pathlib import Path

    from smartcampus.generator.scenario import load_scenario

    path = Path(__file__).parents[2] / "scenarios" / "v2" / "small-l50-room-s1.json"
    problem = apply_config(load_scenario(path), preset("india"))
    assert problem.cal.makeup_only_days == (5,)
    assert problem.exams is not None
    assert {problem.activity(a).kind for a in problem.exams.classes} == {"internal_test"}
    plan = solve(problem, FAST).plan
    assert validate(problem, plan) == []
