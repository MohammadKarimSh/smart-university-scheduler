"""
Member 4: DFS with backtracking.
"""
from dataclasses import dataclass

from ..core.placement_generator import generate_placements


@dataclass
class SearchStats:  # تسجيل الأرقام المطلوبة في تحليل الأداء
    generated: int = 0    # كم موضع نجح في اجتياز القيود وأنشأ جدولاً جزئياً جديداً
    expanded: int = 0     # كم مرة دخلنا لجدول جزئي وحاولنا إضافة جلسة جديدة
    backtracks: int = 0   # كم مرة وصلنا لطريق مسدود واضطررنا للعودة للخلف


def _default_state(problem):
    # imported here so this module loads even while other parts are unfinished
    from ..core.schedule_state import ScheduleState
    return ScheduleState(problem)


def _default_checks():
    from ..constraints.student_constraints import can_assign_for_students
    from ..constraints.resource_constraints import can_assign_for_resources
    return [can_assign_for_students, can_assign_for_resources]


def solve(problem, stats=None, state=None, checks=None):
    """Return {session: placement} for all sessions, or None if impossible."""
    # بتاخد القيم يلي انرسلت للاختبار أو بتاخد القيم الافتراضية الحقيقية
    stats = stats if stats is not None else SearchStats()
    state = state if state is not None else _default_state(problem)
    checks = checks if checks is not None else _default_checks()

    candidates = []
    for session in problem.sessions:
        placements = generate_placements(session, problem.rooms)
        candidates.append((session, placements))

    # hardest first: fewest options, then longest session
    def session_priority(item):
        session, placements = item
        return (len(placements), -session.duration)

    candidates.sort(key=session_priority)
    
     # fail fast: a session with no valid placement even in an empty schedule
    for session, placements in candidates:
        if not any(all(c(session, p, state) for c in checks) for p in placements):
            return None
        
    def backtrack(index):
        if index == len(candidates):
            return True

        session, placements = candidates[index]
        stats.expanded += 1

        for placement in placements:
            if not all(check(session, placement, state) for check in checks):
                continue

            stats.generated += 1
            state.assign(session, placement)

            if backtrack(index + 1):
                return True

            state.unassign(session)
            stats.backtracks += 1

        return False

    return dict(state.assigned) if backtrack(0) else None