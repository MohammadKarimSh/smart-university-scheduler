
import unittest

from scheduler.data.loader import load_sample_problem
from scheduler.visualization.timetable_formatter import (
    format_slot,
    format_timetable
)
from scheduler.models.placement import Placement
from scheduler.models.time_slot import Day


class TestTimetableFormatter(unittest.TestCase):

    def setUp(self):
        self.problem = load_sample_problem()

        self.assignments = {
            "S02": Placement(Day.MONDAY, 2, "L01"),
            "S01": Placement(Day.SUNDAY, 0, "H01")
        }

    def test_start_time(self):
        self.assertEqual(format_slot(0), "08:30")

    def test_middle_time(self):
        self.assertEqual(format_slot(2), "10:30")

    def test_end_time(self):
        self.assertEqual(format_slot(9), "17:30")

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
        self.assertIn("Theory", result)
        self.assertIn("Practical", result)
        self.assertIn("AI4-G1", result)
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
            result.index("Sunday"),
            result.index("Monday")
        )

    def test_empty_schedule(self):
        result = format_timetable(self.problem, {})

        self.assertEqual(len(result.splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
