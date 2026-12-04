"""The "what it cost" card: what a plan changes, in plain counts an officer can read.

Stage values are weighted when priority, fairness or notice terms are on; this card counts classes
and people as they are, so plans under different configurations can be read side by side.
"""

from dataclasses import dataclass

from smartcampus.domain.entities import Activity
from smartcampus.domain.plan import Plan
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.solver.objective import changes_building, is_changed, is_makeup


@dataclass(frozen=True)
class CostCard:
    moved_room: int  # classes in another room at their original time
    moved_time: int  # classes at another time inside the recovery window
    makeup: int  # classes moved to a make-up slot after the window
    online: int
    cancelled: int
    cross_building: int  # moved classes that now meet in another building
    people: int  # students and staff of every changed class, counted once per class
    cohorts: int  # cohorts with at least one changed class
    equipment_units: int  # units carried between rooms
    shortest_notice_min: int | None  # plan time to the earliest start a change touches

    @property
    def changed(self) -> int:
        return self.moved_room + self.moved_time + self.makeup + self.online + self.cancelled


def _people(problem: RecoveryProblem, activity: Activity) -> int:
    return problem.cohort(activity.cohort_id).size + len(activity.faculty_ids)


def cost_card(problem: RecoveryProblem, plan: Plan) -> CostCard:
    moved_room = moved_time = makeup = cross = 0
    touched: list[Activity] = []
    first_starts: list[int] = []
    for a in plan.assignments:
        if a.activity_id not in problem.movable_activity_ids:
            continue
        activity = problem.activity(a.activity_id)
        if not is_changed(activity, a.room_id, a.start_min):
            continue
        touched.append(activity)
        first_starts.append(min(activity.start_min, a.start_min))
        if is_makeup(problem, a.start_min):
            makeup += 1
        elif a.start_min != activity.start_min:
            moved_time += 1
        else:
            moved_room += 1
        cross += changes_building(problem, activity, a.room_id)
    dropped = [problem.activity(i) for i in sorted(plan.cancelled | plan.online)]
    touched += dropped
    first_starts += [a.start_min for a in dropped]
    notice = min(first_starts) - problem.plan_time_min if first_starts else None
    return CostCard(
        moved_room=moved_room,
        moved_time=moved_time,
        makeup=makeup,
        online=len(plan.online),
        cancelled=len(plan.cancelled),
        cross_building=cross,
        people=sum(_people(problem, a) for a in touched),
        cohorts=len({a.cohort_id for a in touched}),
        equipment_units=sum(m.units for m in plan.moves),
        shortest_notice_min=notice,
    )


def format_cost_card(card: CostCard) -> list[str]:
    notice = "-" if card.shortest_notice_min is None else f"{card.shortest_notice_min} min"
    return [
        f"What it costs: {card.changed} classes changed, {card.people} people, "
        f"{card.cohorts} cohorts",
        f"  new room {card.moved_room}, new time {card.moved_time}, make-up {card.makeup}, "
        f"online {card.online}, cancelled {card.cancelled}",
        f"  other building {card.cross_building}, equipment units moved {card.equipment_units}, "
        f"shortest notice {notice}",
    ]
