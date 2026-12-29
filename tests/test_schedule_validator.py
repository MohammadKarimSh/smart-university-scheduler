import os
import sys
import unittest
from dataclasses import replace

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from scheduler.data.loader import build_problem, load_sample_problem
from scheduler.data.sample_data import get_medium_data
from scheduler.models.placement import Placement
from scheduler.models.time_slot import Day
from scheduler.validation.schedule_validator import (
    ValidationResult,
    validate_schedule,
)


def labs_data():
    return {
        "cohorts": [{"id": "Y4", "year": 4, "specialization": "AI"}],
        "groups": [
            {"id": "G1", "cohort_id": "Y4"},
            {"id": "G2", "cohort_id": "Y4"},
        ],
        "courses": [
            {"id": "C01", "name": "Lab Course", "cohort_ids": ["Y4"]}
        ],
        "instructors": [
            {"id": "I01", "name": "Dr. A"},
            {"id": "I02", "name": "Dr. B"},
        ],
        "rooms": [
            {"id": "L01", "name": "Lab 1", "room_type": "Lab"},
            {"id": "L02", "name": "Lab 2", "room_type": "Lab"},
        ],
        "sessions": [
            {
                "id": "S1",
                "course_id": "C01",
                "instructor_id": "I01",
                "kind": "lab",
                "batches": ["Y4"],
                "duration": 2,
                "group": "G1",
            },
            {
                "id": "S2",
                "course_id": "C01",
                "instructor_id": "I02",
                "kind": "lab",
                "batches": ["Y4"],
                "duration": 2,
                "group": "G2",
            },
        ],
    }


class TestValidatorCompleteness(unittest.TestCase):
    def setUp(self):
        self.problem = load_sample_problem()
        self.sessions = {s.id: s for s in self.problem.sessions}
        self.valid = {
            "S01": Placement("Sun", 510, "H01"),
            "S02": Placement("Mon", 510, "L01"),
        }

    def test_valid_schedule_has_no_errors(self):
        result = validate_schedule(self.problem, self.valid)
        self.assertIsInstance(result, ValidationResult)
        self.assertTrue(result.is_valid)
        self.assertTrue(bool(result))
        self.assertEqual(result.errors, [])

    def test_accepts_session_objects_as_keys(self):
        schedule = {
            self.sessions["S01"]: self.valid["S01"],
            self.sessions["S02"]: self.valid["S02"],
        }
        self.assertTrue(validate_schedule(self.problem, schedule).is_valid)

    def test_missing_session_is_rejected(self):
        result = validate_schedule(self.problem, {"S01": self.valid["S01"]})
        self.assertFalse(result.is_valid)
        self.assertTrue(any("[complete]" in e and "S02" in e for e in result.errors))

    def test_unknown_session_is_rejected(self):
        schedule = dict(self.valid)
        schedule["S99"] = Placement("Tue", 510, "H01")
        result = validate_schedule(self.problem, schedule)
        self.assertTrue(any("[unknown]" in e and "S99" in e for e in result.errors))

    def test_duplicate_session_is_rejected(self):
        schedule = {
            "S01": self.valid["S01"],
            self.sessions["S01"]: self.valid["S01"],
            "S02": self.valid["S02"],
        }
        result = validate_schedule(self.problem, schedule)
        self.assertTrue(any("[duplicate]" in e and "S01" in e for e in result.errors))

    def test_empty_schedule_lists_all_missing_sessions(self):
        result = validate_schedule(self.problem, {})
        self.assertEqual(len(result.errors), 2)


class TestValidatorTime(unittest.TestCase):
    def setUp(self):
        self.problem = load_sample_problem()
        self.valid = {
            "S01": Placement("Sun", 510, "H01"),
            "S02": Placement("Mon", 510, "L01"),
        }

    def check(self, sid, placement):
        schedule = dict(self.valid)
        schedule[sid] = placement
        return validate_schedule(self.problem, schedule)

    def test_invalid_day(self):
        result = self.check("S02", Placement("Fri", 510, "L01"))
        self.assertTrue(any("[time]" in e and "day" in e for e in result.errors))

    def test_before_day_start(self):
        result = self.check("S02", Placement("Mon", 480, "L01"))
        self.assertTrue(any("[time]" in e for e in result.errors))

    def test_not_slot_aligned(self):
        result = self.check("S02", Placement("Mon", 540, "L01"))
        self.assertTrue(any("[time]" in e for e in result.errors))

    def test_ends_after_day_end(self):
        # S01 lasts 3 hours: 15:30 + 3h = 18:30 > 17:30
        result = self.check("S01", Placement("Sun", 930, "H01"))
        self.assertTrue(any("[time]" in e for e in result.errors))

    def test_ends_exactly_at_day_end(self):
        # S02 lasts 2 hours: 15:30 + 2h = 17:30
        result = self.check("S02", Placement("Mon", 930, "L01"))
        self.assertTrue(result.is_valid)

    def test_invalid_duration(self):
        problem = load_sample_problem()
        problem.sessions = [
            replace(s, duration=1) if s.id == "S02" else s
            for s in problem.sessions
        ]
        result = validate_schedule(problem, self.valid)
        self.assertTrue(any("[time]" in e and "duration" in e for e in result.errors))


class TestValidatorResources(unittest.TestCase):
    def setUp(self):
        data = get_medium_data()
        data["rooms"].append({"id": "H02", "name": "Hall 2", "room_type": "Hall"})
        data["rooms"].append({"id": "L02", "name": "Lab 2", "room_type": "Lab"})
        self.problem = build_problem(data)
        self.sessions = {s.id: s for s in self.problem.sessions}
        self.valid = {
            "S01": Placement("Sun", 510, "H01"),
            "S02": Placement("Mon", 510, "L01"),
            "S03": Placement("Wed", 570, "L02"),
            "S04": Placement("Tue", 510, "H01"),
            "S05": Placement("Wed", 510, "L01"),
            "S06": Placement("Thu", 510, "L02"),
        }

    def check(self, schedule):
        return validate_schedule(self.problem, schedule)

    def test_valid_medium_schedule(self):
        self.assertTrue(self.check(self.valid).is_valid)

    def test_unknown_room(self):
        schedule = dict(self.valid)
        schedule["S02"] = Placement("Mon", 510, "L99")
        result = self.check(schedule)
        self.assertTrue(any("[room]" in e and "unknown" in e for e in result.errors))

    def test_wrong_room_type(self):
        schedule = dict(self.valid)
        schedule["S01"] = Placement("Sun", 510, "L01")
        result = self.check(schedule)
        self.assertTrue(any("[room-type]" in e for e in result.errors))

    def test_lab_in_hall_is_rejected(self):
        schedule = dict(self.valid)
        schedule["S02"] = Placement("Mon", 510, "H01")
        result = self.check(schedule)
        self.assertTrue(any("[room-type]" in e for e in result.errors))

    def test_unknown_instructor(self):
        problem = build_problem(get_medium_data())
        problem.instructors = [i for i in problem.instructors if i.id != "I01"]
        result = validate_schedule(problem, {
            "S01": Placement("Sun", 510, "H01"),
            "S02": Placement("Mon", 510, "L01"),
        })
        self.assertTrue(any("[instructor]" in e and "unknown" in e for e in result.errors))

    def test_room_conflict(self):
        schedule = dict(self.valid)
        schedule["S04"] = Placement("Sun", 570, "H01")
        result = self.check(schedule)
        self.assertTrue(any("[room]" in e and "conflicts" in e for e in result.errors))

    def test_instructor_conflict(self):
        schedule = dict(self.valid)
        schedule["S06"] = Placement("Wed", 510, "L02")
        result = self.check(schedule)
        self.assertTrue(any("[instructor]" in e and "conflicts" in e for e in result.errors))

    def test_room_availability(self):
        self.problem.rooms = [
            replace(r, availability={Day.MONDAY: {570, 630, 690}})
            if r.id == "L01" else r
            for r in self.problem.rooms
        ]
        result = self.check(self.valid)
        self.assertTrue(any("[room-availability]" in e for e in result.errors))

    def test_instructor_availability(self):
        self.problem.instructors = [
            replace(i, availability={Day.SUNDAY: {510}})
            if i.id == "I01" else i
            for i in self.problem.instructors
        ]
        result = self.check(self.valid)
        self.assertTrue(any("[instructor-availability]" in e for e in result.errors))

    def test_student_conflict_theory_and_lab(self):
        schedule = dict(self.valid)
        schedule["S05"] = Placement("Sun", 510, "L01")
        result = self.check(schedule)
        self.assertTrue(any("[students]" in e and "conflicts" in e for e in result.errors))


class TestValidatorStudentRules(unittest.TestCase):
    def setUp(self):
        self.problem = build_problem(labs_data())

    def test_labs_of_different_groups_can_overlap(self):
        schedule = {
            "S1": Placement("Sun", 510, "L01"),
            "S2": Placement("Sun", 510, "L02"),
        }
        self.assertTrue(validate_schedule(self.problem, schedule).is_valid)

    def test_labs_of_same_group_conflict(self):
        data = labs_data()
        data["sessions"][1]["group"] = "G1"
        problem = build_problem(data)
        schedule = {
            "S1": Placement("Sun", 510, "L01"),
            "S2": Placement("Sun", 510, "L02"),
        }
        result = validate_schedule(problem, schedule)
        self.assertTrue(any("[students]" in e for e in result.errors))

    def test_input_type_errors(self):
        self.assertFalse(validate_schedule(self.problem, []).is_valid)
        self.assertFalse(
            validate_schedule(self.problem, {"S1": "Sun 510 L01"}).is_valid
        )


if __name__ == "__main__":
    unittest.main()
