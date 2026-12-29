import unittest

from scheduler.core.schedule_state import ScheduleState
from scheduler.data.loader import build_problem
from scheduler.data.sample_data import get_sample_data
from scheduler.models.placement import Placement
from scheduler.models.problem import Problem
from scheduler.models.session import Session


EMPTY_DATA = {
    "cohorts": [],
    "groups": [],
    "courses": [],
    "instructors": [],
    "rooms": [],
    "sessions": [],
}


class TestScheduleState(unittest.TestCase):
    def setUp(self):
        self.problem = build_problem(get_sample_data())
        self.sessions = {session.id: session for session in self.problem.sessions}
        self.state = ScheduleState(self.problem)
        self.placement = Placement("Sun", 510, "H01")

    def test_constructor_keeps_problem_and_starts_empty(self):
        self.assertIs(self.state.problem, self.problem)
        self.assertEqual(self.state.assigned, {})
        self.assertEqual(self.state.get_unassigned_sessions(), self.problem.sessions)
        self.assertFalse(self.state.is_complete())

    def test_assign_stores_session_as_key_and_placement_as_value(self):
        session = self.sessions["S01"]
        self.state.assign(session, self.placement)

        self.assertIn(session, self.state.assigned)
        self.assertIs(self.state.assigned[session], self.placement)
        self.assertEqual(len(self.state.assigned), 1)

    def test_assign_rejects_a_session_not_in_problem(self):
        unknown = Session("UNKNOWN", "C01", "I01", "theory", ["Y4-AI"], 3)
        with self.assertRaises(ValueError):
            self.state.assign(unknown, self.placement)

    def test_assign_rejects_non_session_or_non_placement_values(self):
        with self.assertRaises(TypeError):
            self.state.assign("S01", self.placement)
        with self.assertRaises(TypeError):
            self.state.assign(self.sessions["S01"], object())

    def test_assign_rejects_assigning_same_session_twice(self):
        session = self.sessions["S01"]
        self.state.assign(session, self.placement)

        with self.assertRaises(ValueError):
            self.state.assign(session, Placement("Mon", 510, "H01"))

    def test_unassign_by_session_object_removes_assignment(self):
        session = self.sessions["S01"]
        self.state.assign(session, self.placement)

        removed = self.state.unassign(session)

        self.assertIs(removed, self.placement)
        self.assertNotIn(session, self.state.assigned)

    def test_unassign_by_session_id_removes_assignment(self):
        session = self.sessions["S01"]
        self.state.assign(session, self.placement)

        removed = self.state.unassign("S01")

        self.assertIs(removed, self.placement)
        self.assertEqual(self.state.assigned, {})

    def test_unassign_unknown_or_unassigned_session_returns_none(self):
        self.assertIsNone(self.state.unassign("UNKNOWN"))
        self.assertIsNone(self.state.unassign("S01"))

    def test_get_assignment_accepts_session_or_id(self):
        session = self.sessions["S01"]
        self.state.assign(session, self.placement)

        self.assertIs(self.state.get_assignment(session), self.placement)
        self.assertIs(self.state.get_assignment("S01"), self.placement)
        self.assertIsNone(self.state.get_assignment("UNKNOWN"))

    def test_unassigned_sessions_are_returned_in_problem_order(self):
        first, second = self.problem.sessions
        self.state.assign(first, self.placement)

        self.assertEqual(self.state.get_unassigned_sessions(), [second])

    def test_is_complete_only_after_all_sessions_are_assigned(self):
        self.state.assign(self.sessions["S01"], self.placement)
        self.assertFalse(self.state.is_complete())

        self.state.assign(self.sessions["S02"], Placement("Mon", 510, "L01"))
        self.assertTrue(self.state.is_complete())
        self.assertEqual(self.state.get_unassigned_sessions(), [])

    def test_empty_problem_is_complete(self):
        empty_problem = build_problem(EMPTY_DATA)
        empty_state = ScheduleState(empty_problem)

        self.assertTrue(empty_state.is_complete())
        self.assertEqual(empty_state.get_unassigned_sessions(), [])

    def test_duplicate_session_ids_in_problem_are_rejected(self):
        duplicated_problem = Problem(
            cohorts=self.problem.cohorts,
            groups=self.problem.groups,
            courses=self.problem.courses,
            instructors=self.problem.instructors,
            rooms=self.problem.rooms,
            sessions=[self.problem.sessions[0], self.problem.sessions[0]],
        )

        with self.assertRaises(ValueError):
            ScheduleState(duplicated_problem)

    def test_formatter_mapping_uses_session_ids_not_session_objects(self):
        session = self.sessions["S01"]
        self.state.assign(session, self.placement)

        assignments = self.state.to_timetable_assignments()

        self.assertEqual(assignments, {"S01": self.placement})
        self.assertTrue(all(isinstance(key, str) for key in assignments))


if __name__ == "__main__":
    unittest.main()
