"""The validator check and the CP-SAT encoding of each rule must accept exactly the same plans."""

import pytest
from builders import evolve
from cp_helpers import allows, conflicting_rules
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from strategies import (
    REPRESENTABLE_MODES,
    borrowing_plans,
    borrowing_problems,
    calendar_problems,
    exam_problems,
    fallback_problems,
    loans,
    phase1_problems,
    plans,
    plans_with_online,
    problems,
)

from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.rules._shared import online_eligible
from smartcampus.rules.base import RuleId
from smartcampus.rules.registry import ALL_RULES, RULES_BY_ID, HardRule
from smartcampus.rules.validator import validate


@pytest.mark.parametrize("rule", ALL_RULES, ids=lambda r: r.id.value)
@settings(max_examples=60)
@given(data=st.data())
def test_check_and_encoding_agree_on_every_representable_plan(
    rule: HardRule, data: st.DataObject
) -> None:
    problem = data.draw(problems())
    plan = data.draw(plans(problem, modes=REPRESENTABLE_MODES))
    assert (rule.check(problem, plan) == []) == allows(problem, plan, [rule]), rule.check(
        problem, plan
    )


@settings(max_examples=100)
@given(data=st.data())
def test_validator_and_full_model_agree_with_loans_still_out(data: st.DataObject) -> None:
    problem = data.draw(phase1_problems())
    plan = data.draw(plans(problem, modes=REPRESENTABLE_MODES))
    violations = validate(problem, plan)
    assert (violations == []) == allows(problem, plan), violations


@settings(max_examples=100)
@given(data=st.data())
def test_validator_and_full_model_agree_even_on_malformed_plans(data: st.DataObject) -> None:
    """Plans the variables cannot express (unknown ids, off-grid times) must fail a check."""
    problem = data.draw(problems())
    plan = data.draw(plans(problem, modes=REPRESENTABLE_MODES, wild=True))
    violations = validate(problem, plan)
    assert (violations == []) == allows(problem, plan), violations


@settings(max_examples=60)
@given(problem=problems(all_movable=True))
def test_the_full_model_can_always_cancel(problem: RecoveryProblem) -> None:
    cancel_all = Plan(based_on_version=0, cancelled=problem.movable_activity_ids)
    assert allows(problem, cancel_all)


@settings(max_examples=60)
@given(data=st.data())
def test_infeasible_core_names_at_least_one_really_violated_rule(data: st.DataObject) -> None:
    problem = data.draw(problems())
    plan = data.draw(plans(problem, modes=REPRESENTABLE_MODES))
    violated = {v.rule for v in validate(problem, plan)}
    assume(violated)
    core = conflicting_rules(problem, plan)
    assert core, "an infeasible plan must produce a non-empty core"
    assert core & violated


@settings(max_examples=80)
@given(data=st.data())
def test_r4_check_and_encoding_agree_when_only_stock_can_go_wrong(data: st.DataObject) -> None:
    problem = data.draw(borrowing_problems())
    plan = data.draw(borrowing_plans(problem))
    rule = RULES_BY_ID[RuleId.R4]
    assert (rule.check(problem, plan) == []) == allows(problem, plan, [rule]), rule.check(
        problem, plan
    )


@settings(max_examples=80)
@given(data=st.data())
def test_r4_check_and_encoding_agree_on_stock_with_loans_still_out(data: st.DataObject) -> None:
    base = data.draw(borrowing_problems())
    problem = evolve(base, loans=data.draw(loans(base)))
    plan = data.draw(borrowing_plans(problem))
    rule = RULES_BY_ID[RuleId.R4]
    assert (rule.check(problem, plan) == []) == allows(problem, plan, [rule]), rule.check(
        problem, plan
    )


@settings(max_examples=150)
@given(data=st.data())
def test_validator_and_full_model_agree_with_make_up_slots_and_online(
    data: st.DataObject,
) -> None:
    problem = data.draw(fallback_problems())
    plan = data.draw(plans_with_online(problem, modes=REPRESENTABLE_MODES))
    violations = validate(problem, plan)
    assert (violations == []) == allows(problem, plan), violations


@pytest.mark.parametrize("rule", [RULES_BY_ID[RuleId.R1], RULES_BY_ID[RuleId.R6]], ids=["R1", "R6"])
@settings(max_examples=80)
@given(data=st.data())
def test_r1_and_r6_agree_alone_with_online_classes(rule: HardRule, data: st.DataObject) -> None:
    problem = data.draw(fallback_problems())
    plan = data.draw(plans_with_online(problem, modes=REPRESENTABLE_MODES))
    # online for a class that may not go online is R1's to refuse; no variable can express it
    eligible = {a for a in plan.online if online_eligible(problem, problem.activity(a))}
    plan = plan.model_copy(update={"online": frozenset(eligible)})
    assert (rule.check(problem, plan) == []) == allows(problem, plan, [rule])


@settings(max_examples=100)
@given(data=st.data())
def test_validator_and_full_model_agree_under_another_calendar(data: st.DataObject) -> None:
    problem = data.draw(calendar_problems())
    plan = data.draw(plans_with_online(problem, modes=REPRESENTABLE_MODES))
    violations = validate(problem, plan)
    assert (violations == []) == allows(problem, plan), violations


@pytest.mark.parametrize(
    "rule", [RULES_BY_ID[r] for r in (RuleId.R1, RuleId.R3, RuleId.R9)], ids=["R1", "R3", "R9"]
)
@settings(max_examples=80)
@given(data=st.data())
def test_exam_rules_agree_alone(rule: HardRule, data: st.DataObject) -> None:
    problem = data.draw(exam_problems())
    plan = data.draw(plans(problem, modes=REPRESENTABLE_MODES))
    assert (rule.check(problem, plan) == []) == allows(problem, plan, [rule]), rule.check(
        problem, plan
    )


@settings(max_examples=120)
@given(data=st.data())
def test_validator_and_full_model_agree_with_exams(data: st.DataObject) -> None:
    problem = data.draw(exam_problems())
    plan = data.draw(plans(problem, modes=REPRESENTABLE_MODES))
    violations = validate(problem, plan)
    assert (violations == []) == allows(problem, plan), violations
