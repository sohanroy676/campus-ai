"""R1 assignment: every affected activity gets exactly one (room, start_slot), is held online (if it
may be), or is cancelled. Starts lie in the window, or in the make-up days for a class that may
take a make-up slot (ADR 0016)."""

from collections import Counter

from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.rules._shared import makeup_eligible, online_eligible, valid_starts
from smartcampus.rules.base import RuleId, Violation
from smartcampus.rules.variables import DecisionVars


def check(problem: RecoveryProblem, plan: Plan) -> list[Violation]:
    out: list[Violation] = []
    movable = problem.movable_activity_ids
    counts = Counter(asg.activity_id for asg in plan.assignments)
    for activity_id in sorted(movable):
        placed, cancelled = counts[activity_id], activity_id in plan.cancelled
        online = activity_id in plan.online
        if placed + cancelled + online == 1:
            continue
        if placed + cancelled + online == 0:
            reason = "is neither assigned nor cancelled"
        elif cancelled or online:
            ways = (("assigned", placed), ("cancelled", cancelled), ("online", online))
            reason = f"is both {' and '.join(w for w, on in ways if on)}"
        else:
            reason = f"is assigned {placed} times"
        out.append(Violation(RuleId.R1, f"activity {activity_id} {reason}", (activity_id,)))
    for activity_id in sorted(plan.online & movable):
        if not online_eligible(problem, problem.activity(activity_id)):
            out.append(
                Violation(
                    RuleId.R1, f"activity {activity_id} may not be held online", (activity_id,)
                )
            )
    for activity_id in sorted((set(counts) | plan.cancelled | plan.online) - movable):
        out.append(
            Violation(
                RuleId.R1, f"activity {activity_id} is not an affected activity", (activity_id,)
            )
        )
    rooms = {r.id for r in problem.campus.rooms}
    # valid starts depend only on the length and on whether a make-up slot is allowed
    starts_by_kind: dict[tuple[int, bool], frozenset[int]] = {}
    for asg in plan.assignments:
        if asg.activity_id not in movable:
            continue
        if asg.room_id not in rooms:
            out.append(
                Violation(
                    RuleId.R1, f"unknown room {asg.room_id}", (asg.activity_id,), (asg.room_id,)
                )
            )
            continue
        activity = problem.activity(asg.activity_id)
        key = (activity.duration_min, makeup_eligible(problem, activity))
        if key not in starts_by_kind:
            starts_by_kind[key] = frozenset(valid_starts(problem, activity))
        if asg.start_min not in starts_by_kind[key]:
            out.append(
                Violation(
                    RuleId.R1,
                    f"activity {asg.activity_id} cannot start at minute {asg.start_min}: "
                    "not a slot inside the recovery window and a teaching day",
                    (asg.activity_id,),
                    (asg.room_id,),
                )
            )
    return out


def post(ctx: DecisionVars) -> None:
    lit = ctx.rule_lit[RuleId.R1]
    for activity_id in sorted(ctx.cancelled):
        placed = [o.var for o in ctx.options[activity_id] if o.var is not None]
        online = [ctx.online[activity_id]] if activity_id in ctx.online else []
        ctx.model.add(sum(placed) + sum(online) + ctx.cancelled[activity_id] == 1).only_enforce_if(
            lit
        )
