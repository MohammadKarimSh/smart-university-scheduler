import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from scheduler.algorithms.dfs import solve, SearchStats
from scheduler.models.room import Room, RoomType


class FakeState:
    def __init__(self):
        self.assigned = {}

    def assign(self, session, placement):
        self.assigned[session.id] = placement

    def unassign(self, session):
        del self.assigned[session.id]


def session(sid):
    return SimpleNamespace(id=sid, kind="theory", duration=2)


PROBLEM = SimpleNamespace(
    sessions=[session("A"), session("B")],
    rooms=[Room("H1", "Hall 1", RoomType.HALL)],
)


class TestDFS(unittest.TestCase):
    def test_finds_complete_schedule(self):
        result = solve(PROBLEM, state=FakeState(), checks=[])
        self.assertEqual(set(result), {"A", "B"})

    def test_backtracks(self):
        # B is only allowed on Sunday 08:30, which A takes first
        def check(s, p, state):
            first = (p.day, p.start) == ("Sun", 510)
            if s.id == "B":
                return first
            return not any((o.day, o.start) == (p.day, p.start)
                           for o in state.assigned.values())

        # prevent B from taking the same time as A to force backtracking
        def check_b_free(s, p, state):
            if s.id == "B" and "A" in state.assigned:
                a = state.assigned["A"]
                return (a.day, a.start) != (p.day, p.start)
            return True

        stats = SearchStats()
        result = solve(PROBLEM, stats, FakeState(), [check, check_b_free])
        self.assertNotEqual((result["A"].day, result["A"].start), ("Sun", 510))
        self.assertGreater(stats.backtracks, 0)

    def test_no_solution(self):
        state = FakeState()
        result = solve(PROBLEM, state=state,
                       checks=[lambda s, p, st: s.id != "B"])
        self.assertIsNone(result)
        self.assertEqual(state.assigned, {})


if __name__ == "__main__":
    unittest.main()