from scheduler.constraints.time_constraints import is_valid_time, overlaps

def share_students(s1, s2) -> bool:
    common = set(s1.batches) & set(s2.batches)
    if not common:
        return False
    if s1.kind == "lab" and s2.kind == "lab":
        return s1.group == s2.group
    return True

def can_assign_for_students(session, placement, state) -> bool:
    if not is_valid_time(session, placement):
        return False
    for other, other_p in state.assigned.items():
        if other is session:
            continue
        if share_students(session, other) and overlaps(session, placement, other, other_p):
            return False
    return True

def validate_student_rules(schedule) -> list[str]:
    errors = []
    items = list(schedule.items())
    for s, p in items:
        if not is_valid_time(s, p):
            errors.append(f"[time] {s.id}: invalid time {p.day} start={p.start} dur={s.duration}h")
    for i in range(len(items)):
        s1, p1 = items[i]
        for j in range(i + 1, len(items)):
            s2, p2 = items[j]
            if share_students(s1, s2) and overlaps(s1, p1, s2, p2):
                errors.append(f"[students] {s1.id} conflicts with {s2.id} on {p1.day}")
    return errors