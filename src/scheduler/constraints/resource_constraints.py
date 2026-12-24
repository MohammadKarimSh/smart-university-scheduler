from ..models.room import RoomType
from ..models.session import SessionType


def _slots(session, placement) -> set[int]:
    """One-hour slots the session occupies (slot 0 = 08:30)."""
    return set(range(placement.start_slot, placement.start_slot + session.duration))


def _overlaps(s1, p1, s2, p2) -> bool:
    return p1.day == p2.day and bool(_slots(s1, p1) & _slots(s2, p2))


def _is_available(resource, day, slots) -> bool:
    # availability=None means always available; a missing day means unavailable
    if resource.availability is None:
        return True
    return slots <= resource.availability.get(day, set())


def _placement_errors(session, placement, problem) -> list[str]:
    """Rules that depend on this session alone."""
    room = next((r for r in problem.rooms if r.id == placement.room_id), None)
    if room is None:
        return [f"[room] {session.id}: unknown room {placement.room_id}"]

    errors = []
    required = RoomType.HALL if session.session_type == SessionType.THEORY else RoomType.LAB
    if room.room_type != required:
        errors.append(f"[room-type] {session.id}: needs a {required.value}, got {room.id}")

    slots = _slots(session, placement)
    if not _is_available(room, placement.day, slots):
        errors.append(f"[room-availability] {session.id}: {room.id} is not available")

    instructor = next((i for i in problem.instructors if i.id == session.instructor_id), None)
    if instructor is None:
        errors.append(f"[instructor] {session.id}: unknown instructor {session.instructor_id}")
    elif not _is_available(instructor, placement.day, slots):
        errors.append(f"[instructor-availability] {session.id}: {instructor.id} is not available")
    return errors


def _conflict_errors(s1, p1, s2, p2) -> list[str]:
    """Rules between two sessions."""
    if not _overlaps(s1, p1, s2, p2):
        return []
    errors = []
    if s1.instructor_id == s2.instructor_id:
        errors.append(f"[instructor] {s1.id} conflicts with {s2.id} on {p1.day.value}")
    if p1.room_id == p2.room_id:
        errors.append(f"[room] {s1.id} conflicts with {s2.id} on {p1.day.value}")
    return errors


def can_assign_for_resources(session, placement, state) -> bool:
    """state needs: .problem (Problem) and .assigned ({Session: Placement})."""
    if _placement_errors(session, placement, state.problem):
        return False
    return not any(
        _conflict_errors(session, placement, other, other_p)
        for other, other_p in state.assigned.items()
        if other.id != session.id
    )


def validate_resource_rules(schedule, problem) -> list[str]:
    errors = []
    items = list(schedule.items())
    for i, (s1, p1) in enumerate(items):
        errors += _placement_errors(s1, p1, problem)
        for s2, p2 in items[i + 1:]:
            errors += _conflict_errors(s1, p1, s2, p2)
    return errors