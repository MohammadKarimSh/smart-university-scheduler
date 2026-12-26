import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src")))

from scheduler.constraints.resource_constraints import (
    can_assign_for_resources, validate_resource_rules,
)
from scheduler.data.loader import build_problem
from scheduler.data.sample_data import get_medium_data
from scheduler.models.placement import Placement
from scheduler.models.time_slot import Day


class TestResourceRules(unittest.TestCase):
    def setUp(self):
        data = get_medium_data()
        data["rooms"].append({"id": "H02", "name": "Hall 2", "room_type": "Hall"})
        self.problem = build_problem(data)
        self.s = {s.id: s for s in self.problem.sessions}

    def check(self, sid, placement, assigned=None):
        state = SimpleNamespace(problem=self.problem, assigned=assigned or {})
        return can_assign_for_resources(self.s[sid], placement, state)

    def test_valid(self):
        self.assertTrue(self.check("S01", Placement("Sun", 510, "H01")))

    def test_wrong_room_type(self):
        self.assertFalse(self.check("S01", Placement("Sun", 510, "L01")))

    def test_instructor_conflict(self):
        taken = {self.s["S01"]: Placement("Sun", 510, "H01")}
        self.assertFalse(self.check("S02", Placement("Sun", 630, "L01"), taken))

    def test_room_conflict(self):
        taken = {self.s["S01"]: Placement("Sun", 510, "H01")}
        self.assertFalse(self.check("S04", Placement("Sun", 570, "H01"), taken))

    def test_other_room_and_instructor_allowed(self):
        taken = {self.s["S01"]: Placement("Sun", 510, "H01")}
        self.assertTrue(self.check("S04", Placement("Sun", 510, "H02"), taken))

    def test_back_to_back_allowed(self):
        taken = {self.s["S01"]: Placement("Sun", 510, "H01")}
        self.assertTrue(self.check("S04", Placement("Sun", 690, "H01"), taken))

    def test_instructor_availability(self):
        self.problem.instructors[0].availability = {Day.SUNDAY: {510, 570, 630}}
        self.assertTrue(self.check("S01", Placement("Sun", 510, "H01")))
        self.assertFalse(self.check("S01", Placement("Sun", 570, "H01")))
        self.assertFalse(self.check("S01", Placement("Mon", 510, "H01")))

    def test_room_availability(self):
        self.problem.rooms[0].availability = {Day.SUNDAY: {750, 810, 870}}
        self.assertFalse(self.check("S01", Placement("Sun", 510, "H01")))

    def test_validator(self):
        schedule = {
            self.s["S01"]: Placement("Sun", 510, "H01"),
            self.s["S04"]: Placement("Sun", 510, "H01"),
        }
        self.assertEqual(len(validate_resource_rules(schedule, self.problem)), 1)


if __name__ == "__main__":
    unittest.main()