"""
Member 4: DFS with backtracking.
"""
from dataclasses import dataclass

from ..core.placement_generator import generate_placements


@dataclass
class SearchStats:
    generated: int = 0    # candidate placements that passed all constraints
    expanded: int = 0     # partial schedules we tried to extend
    backtracks: int = 0   # assignments we had to undo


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
    stats = stats if stats is not None else SearchStats()
    state = state if state is not None else _default_state(problem)
    checks = checks if checks is not None else _default_checks()

    candidates = [
        (session, generate_placements(session, problem.rooms))
        for session in problem.sessions
    ]
    # hardest first: fewest options, then longest session
    candidates.sort(key=lambda item: (len(item[1]), -item[0].duration))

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