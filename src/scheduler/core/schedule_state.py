from __future__ import annotations

from ..models.placement import Placement
from ..models.problem import Problem
from ..models.session import Session


class ScheduleState:
    """Mutable state of the timetable while the search algorithm runs.

    ``assigned`` deliberately uses Session objects as keys because the current
    student/resource constraint functions iterate over ``state.assigned`` and
    expect each key to expose Session fields such as ``batches`` and
    ``instructor_id``.

    The state stores the canonical Session objects from ``problem.sessions``.
    This is important because Session uses ``eq=False`` and therefore compares
    by object identity.
    """

    def __init__(self, problem: Problem) -> None:
        self.problem = problem
        self.assigned: dict[Session, Placement] = {}
        self._sessions_by_id: dict[str, Session] = {}

        for session in problem.sessions:
            if session.id in self._sessions_by_id:
                raise ValueError(f"Duplicate session ID in problem: {session.id}")
            self._sessions_by_id[session.id] = session

    @staticmethod
    def _session_id(session: Session | str) -> str:
        if isinstance(session, Session):
            return session.id
        if isinstance(session, str):
            return session
        raise TypeError("session must be a Session object or a string ID")

    def _canonical_session(self, session: Session | str) -> Session | None:
        return self._sessions_by_id.get(self._session_id(session))

    def assign(self, session: Session, placement: Placement) -> None:
        """Assign a known session to a placement.

        Constraint checking is intentionally not performed here. DFS must call
        the student and resource constraint functions before calling assign().
        """
        if not isinstance(session, Session):
            raise TypeError("session must be a Session object")
        if not isinstance(placement, Placement):
            raise TypeError("placement must be a Placement object")

        canonical = self._canonical_session(session)
        if canonical is None:
            raise ValueError(
                f"Session {session.id!r} does not belong to this problem"
            )
        if canonical in self.assigned:
            raise ValueError(f"Session {session.id!r} is already assigned")

        self.assigned[canonical] = placement

    def unassign(self, session: Session | str) -> Placement | None:
        """Remove an assignment by Session object or session ID.

        Returns the removed Placement. Returns None if the session is not
        assigned (or its ID is not part of this Problem).
        """
        canonical = self._canonical_session(session)
        if canonical is None:
            return None
        return self.assigned.pop(canonical, None)

    def get_assignment(self, session: Session | str) -> Placement | None:
        """Return a session's current Placement, or None if unassigned."""
        canonical = self._canonical_session(session)
        if canonical is None:
            return None
        return self.assigned.get(canonical)

    def get_unassigned_sessions(
        self, problem: Problem | None = None
    ) -> list[Session]:
        """Return unscheduled sessions, preserving Problem.sessions order.

        ``problem`` is optional for compatibility with the project plan. By
        default, the Problem passed to the constructor is used.
        """
        target_problem = problem if problem is not None else self.problem
        assigned_ids = {session.id for session in self.assigned}
        return [
            session
            for session in target_problem.sessions
            if session.id not in assigned_ids
        ]

    def is_complete(self, problem: Problem | None = None) -> bool:
        """Return True only when every required session is assigned once."""
        target_problem = problem if problem is not None else self.problem
        required_ids = [session.id for session in target_problem.sessions]
        if len(required_ids) != len(set(required_ids)):
            return False
        assigned_ids = [session.id for session in self.assigned]
        return (
            len(assigned_ids) == len(required_ids)
            and len(assigned_ids) == len(set(assigned_ids))
            and set(assigned_ids) == set(required_ids)
        )

    def to_timetable_assignments(self) -> dict[str, Placement]:
        """Convert to the ID-keyed mapping expected by format_timetable()."""
        return {
            session.id: placement
            for session, placement in self.assigned.items()
        }
