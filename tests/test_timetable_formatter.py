import unittest

from scheduler.data.loader import load_sample_problem
from scheduler.visualization.timetable_formatter import (
    format_slot,
    format_timetable
)
from scheduler.models.placement import Placement


class TestTimetableFormatter(unittest.TestCase):

    def setUp(self):
        self.problem = load_sample_problem()

        self.assignments = {
            "S02": Placement("Mon", 630, "L01"),
            "S01": Placement("Sun", 510, "H01")
        }

    def test_start_time(self):
        self.assertEqual(format_slot(510), "08:30")

    def test_middle_time(self):
        self.assertEqual(format_slot(630), "10:30")

    def test_end_time(self):
        self.assertEqual(format_slot(1050), "17:30")

    def test_row_count(self):
        result = format_timetable(
            self.problem, self.assignments
        )

        self.assertEqual(len(result.splitlines()), 3)

    def test_session_details(self):
        result = format_timetable(
            self.problem, self.assignments
        )

        self.assertIn("Search Algorithms", result)
        self.assertIn("Dr. Basel", result)
        self.assertIn("Hall 1", result)
        self.assertIn("Lab 1", result)
        self.assertIn("theory", result)
        self.assertIn("lab", result)
        self.assertIn("Y4-AI", result)
        self.assertIn("Y4-AI-G1", result)
        self.assertIn("All", result)

    def test_session_times(self):
        result = format_timetable(
            self.problem, self.assignments
        )

        self.assertIn("08:30 - 11:30", result)
        self.assertIn("10:30 - 12:30", result)

    def test_day_order(self):
        result = format_timetable(
            self.problem, self.assignments
        )

        self.assertLess(
            result.index("Sun"),
            result.index("Mon")
        )

    def test_empty_schedule(self):
        result = format_timetable(self.problem, {})

        self.assertEqual(len(result.splitlines()), 1)


if __name__ == "__main__":
    unittest.main()