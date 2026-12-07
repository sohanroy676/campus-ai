"""Maintenance in idle slots (Phase 6, ADR 0020).

Jobs (service an AC, check a power board ...) go into slots where their room has no class, no
fault and no hold, inside the calendar's open hours, before their due day, with at most `crews`
jobs at once. Riskier rooms and earlier due days go first; each job takes the earliest slot that
fits. The schedule never moves a class: every job becomes a planned closure (a `maintenance`
fault) that, added to the scenario, affects no class (checked by `impact/`).
"""

import csv
import io
from dataclasses import dataclass
from pathlib import Path

from smartcampus.domain.entities import Fault
from smartcampus.domain.problem import RecoveryProblem
from smartcampus.domain.time import Interval
from smartcampus.rules._shared import intervals_overlap, room_closures

MAX_JOBS_BYTES = 1_000_000


@dataclass(frozen=True)
class Job:
    id: str
    room_id: str
    minutes: int
    due_day: int  # last day (0 = Monday) by which it must be done


@dataclass(frozen=True)
class Scheduled:
    job: Job
    start: int

    @property
    def interval(self) -> Interval:
        return Interval(start=self.start, end=self.start + self.job.minutes)


@dataclass(frozen=True)
class MaintenancePlan:
    scheduled: tuple[Scheduled, ...]
    unscheduled: tuple[Job, ...]  # no idle slot before the due day

    def faults(self) -> tuple[Fault, ...]:
        """Planned closures for the scenario: kind `maintenance`."""
        return tuple(
            Fault(
                id=f"mnt-{s.job.id}", room_id=s.job.room_id, kind="maintenance", interval=s.interval
            )
            for s in self.scheduled
        )


class JobError(Exception):
    """The job list cannot be read; the message names the line."""


def read_jobs(path: Path) -> list[Job]:
    """`jobs.csv`: id, room, minutes, due_day (0 = Monday)."""
    try:
        if path.stat().st_size > MAX_JOBS_BYTES:
            raise JobError(f"{path.name}: over the {MAX_JOBS_BYTES}-byte limit")
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise JobError(f"{path.name}: cannot read as UTF-8 text ({error})") from error
    jobs = []
    for number, row in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        try:
            job = Job(
                id=row["id"].strip(),
                room_id=row["room"].strip(),
                minutes=int(row["minutes"]),
                due_day=int(row["due_day"]),
            )
        except (KeyError, ValueError, AttributeError) as error:
            raise JobError(f"{path.name}:{number}: bad row ({error})") from error
        if not job.id or job.minutes <= 0 or not 0 <= job.due_day <= 6:
            raise JobError(f"{path.name}:{number}: needs an id, minutes > 0, due_day 0 to 6")
        jobs.append(job)
    if len({j.id for j in jobs}) != len(jobs):
        raise JobError(f"{path.name}: a job id is used twice")
    return jobs


def schedule_maintenance(
    problem: RecoveryProblem, jobs: list[Job], crews: int = 1
) -> MaintenancePlan:
    """Each job in the earliest idle slot of its room, after plan time and by its due day."""
    rooms = {r.id: r for r in problem.campus.rooms}
    unknown = sorted({j.room_id for j in jobs} - set(rooms))
    if unknown:
        raise JobError(f"job(s) in unknown room(s): {', '.join(unknown)}")
    if crews < 1:
        raise JobError("at least one crew is needed")
    busy: dict[str, list[tuple[int, int]]] = {r: [] for r in rooms}
    for activity in problem.activities:
        busy[activity.room_id].append(
            (activity.start_min, activity.start_min + activity.duration_min)
        )
    for room_id, closed in room_closures(problem).items():
        busy[room_id].extend(closed)
    crew_use: list[tuple[int, int]] = []
    order = sorted(jobs, key=lambda j: (-(rooms[j.room_id].risk or 0), j.due_day, j.id))
    scheduled: list[Scheduled] = []
    unscheduled: list[Job] = []
    for job in order:
        start = _first_fit(problem, job, busy[job.room_id], crew_use, crews)
        if start is None:
            unscheduled.append(job)
            continue
        end = start + job.minutes
        busy[job.room_id].append((start, end))
        crew_use.append((start, end))
        scheduled.append(Scheduled(job, start))
    return MaintenancePlan(
        tuple(sorted(scheduled, key=lambda s: (s.start, s.job.id))),
        tuple(sorted(unscheduled, key=lambda j: j.id)),
    )


def _first_fit(
    problem: RecoveryProblem,
    job: Job,
    busy: list[tuple[int, int]],
    crew_use: list[tuple[int, int]],
    crews: int,
) -> int | None:
    cal = problem.cal
    days = tuple(d for d in cal.open_days if d <= job.due_day)
    for start in cal.slot_starts(days):
        end = start + job.minutes
        if start < problem.plan_time_min or not cal.inside_day(
            Interval(start=start, end=end), days
        ):
            continue
        if any(intervals_overlap(start, end, s, e) for s, e in busy):
            continue
        if sum(intervals_overlap(start, end, s, e) for s, e in crew_use) >= crews:
            continue
        return start
    return None
