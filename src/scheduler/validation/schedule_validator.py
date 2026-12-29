"""Member 5: independent validator for a complete schedule.

This module does not call the DFS search or the constraint checks used during
the search. It re-checks the final schedule on its own, so it can catch bugs
in the search or in the constraint modules.
"""

from dataclasses import dataclass, field

from ..models.placement import Placement
from ..models.room import RoomType
from ..models.session import Session
from ..models.time_slot import Day

WORK_DAYS = tuple(day.value for day in Day)
DAY_START = 8 * 60 + 30
DAY_END = 17 * 60 + 30
SLOT = 60
ALLOWED_DURATIONS = (2, 3)


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def __bool__(self) -> bool:
        return self.is_valid


def _session_id(key) -> str:
    if isinstance(key, Session):
        return key.id
    if isinstance(key, str):
        return key
    raise TypeError("schedule keys must be Session objects or session IDs")


def _end(session, placement) -> int:
    return placement.start + session.duration * 60


def _overlaps(s1, p1, s2, p2) -> bool:
    if p1.day != p2.day:
        return False
    return p1.start < _end(s2, p2) and p2.start < _end(s1, p1)


def _occupied_slots(session, placement) -> set[int]:
    return set(
        range(
            placement.start,
            placement.start + session.duration * 60,
            SLOT,
        )
    )


def _is_available(resource, day: str, slots: set[int]) -> bool:
    if resource.availability is None:
        return True
    return slots <= resource.availability.get(Day(day), set())


def _share_students(s1, s2) -> bool:
    if not (set(s1.batches) & set(s2.batches)):
        return False
    if s1.kind == "lab" and s2.kind == "lab":
        return s1.group == s2.group
    return True


def _normalize_schedule(problem, schedule, errors):
    by_id = {session.id: session for session in problem.sessions}
    entries = {}

    for key, placement in schedule.items():
        sid = _session_id(key)

        if sid not in by_id:
            errors.append(f"[unknown] session {sid} is not part of the problem")
            continue

        if sid in entries:
            errors.append(f"[duplicate] session {sid} is assigned more than once")
            continue

        entries[sid] = (by_id[sid], placement)

    for session in problem.sessions:
        if session.id not in entries:
            errors.append(f"[complete] session {session.id} is not assigned")

    return entries


def _time_errors(session, placement) -> list[str]:
    errors = []

    if placement.day not in WORK_DAYS:
        errors.append(f"[time] {session.id}: invalid day {placement.day}")

    if session.duration not in ALLOWED_DURATIONS:
        errors.append(f"[time] {session.id}: invalid duration {session.duration}")

    if (
        placement.start < DAY_START
        or (placement.start - DAY_START) % SLOT != 0
    ):
        errors.append(f"[time] {session.id}: invalid start {placement.start}")

    if _end(session, placement) > DAY_END:
        errors.append(f"[time] {session.id}: ends after {DAY_END}")

    return errors


def _resource_errors(session, placement, problem) -> list[str]:
    errors = []

    room = next((r for r in problem.rooms if r.id == placement.room), None)
    if room is None:
        errors.append(f"[room] {session.id}: unknown room {placement.room}")
    else:
        required = RoomType.HALL if session.kind == "theory" else RoomType.LAB
        if room.room_type != required:
            errors.append(
                f"[room-type] {session.id}: needs a {required.value}, got {room.id}"
            )

        slots = _occupied_slots(session, placement)
        if placement.day in WORK_DAYS and not _is_available(
            room, placement.day, slots
        ):
            errors.append(
                f"[room-availability] {session.id}: {room.id} is not available"
            )

    instructor = next(
        (i for i in problem.instructors if i.id == session.instructor_id),
        None,
    )
    if instructor is None:
        errors.append(
            f"[instructor] {session.id}: unknown instructor {session.instructor_id}"
        )
    else:
        slots = _occupied_slots(session, placement)
        if placement.day in WORK_DAYS and not _is_available(
            instructor, placement.day, slots
        ):
            errors.append(
                f"[instructor-availability] {session.id}: "
                f"{instructor.id} is not available"
            )

    return errors


def validate_schedule(problem, schedule) -> ValidationResult:
    """Check a full schedule independently.

    ``schedule`` maps Session objects (or session IDs) to Placement objects.
    Returns a ValidationResult with a list of errors. An empty list means the
    schedule is complete and satisfies every hard constraint.
    """
    if not isinstance(schedule, dict):
        return ValidationResult(["[input] schedule must be a dict"])

    for placement in schedule.values():
        if not isinstance(placement, Placement):
            return ValidationResult(["[input] schedule values must be Placements"])

    errors: list[str] = []
    entries = _normalize_schedule(problem, schedule, errors)

    for session, placement in entries.values():
        errors += _time_errors(session, placement)
        errors += _resource_errors(session, placement, problem)

    items = list(entries.values())
    for i, (s1, p1) in enumerate(items):
        for s2, p2 in items[i + 1:]:
            if not _overlaps(s1, p1, s2, p2):
                continue

            if s1.instructor_id == s2.instructor_id:
                errors.append(
                    f"[instructor] {s1.id} conflicts with {s2.id} on {p1.day}"
                )

            if p1.room == p2.room:
                errors.append(
                    f"[room] {s1.id} conflicts with {s2.id} on {p1.day}"
                )

            if _share_students(s1, s2):
                errors.append(
                    f"[students] {s1.id} conflicts with {s2.id} on {p1.day}"
                )

    return ValidationResult(errors)
