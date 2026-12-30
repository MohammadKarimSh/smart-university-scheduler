import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from scheduler.algorithms.dfs import SearchStats, solve
from scheduler.core.schedule_state import ScheduleState
from scheduler.data.loader import build_problem, load_sample_problem
from scheduler.data.sample_data import (
    get_backtrack_data,
    get_easy_data,
    get_hard_data,
    get_impossible_data,
    get_medium_data,
)
from scheduler.validation.schedule_validator import validate_schedule
from scheduler.visualization.timetable_formatter import format_timetable


def run_problem(problem):
    state = ScheduleState(problem)
    stats = SearchStats()
    schedule = solve(problem, stats=stats, state=state)
    return schedule, state, stats


class TestIntegration(unittest.TestCase):
    def test_sample_end_to_end(self):
        problem = load_sample_problem()
        schedule, state, stats = run_problem(problem)

        self.assertIsNotNone(schedule)
        self.assertTrue(state.is_complete())
        self.assertEqual(len(schedule), len(problem.sessions))
        self.assertGreater(stats.generated, 0)
        self.assertGreater(stats.expanded, 0)

        result = validate_schedule(problem, schedule)
        self.assertTrue(result.is_valid, result.errors)

        assignments = state.to_timetable_assignments()
        self.assertTrue(all(isinstance(k, str) for k in assignments))
        table = format_timetable(problem, assignments)
        self.assertIn("Search Algorithms", table)
        self.assertIn("Dr. Basel", table)

    def test_easy_end_to_end(self):
        problem = build_problem(get_easy_data())
        schedule, state, _ = run_problem(problem)
        self.assertIsNotNone(schedule)
        self.assertTrue(state.is_complete())
        self.assertTrue(validate_schedule(problem, schedule).is_valid)

    def test_medium_end_to_end(self):
        problem = build_problem(get_medium_data())
        schedule, state, _ = run_problem(problem)
        self.assertIsNotNone(schedule)
        self.assertTrue(state.is_complete())
        result = validate_schedule(problem, schedule)
        self.assertTrue(result.is_valid, result.errors)

    def test_hard_end_to_end(self):
        problem = build_problem(get_hard_data())
        schedule, state, _ = run_problem(problem)
        self.assertIsNotNone(schedule)
        self.assertEqual(len(schedule), 36)
        self.assertTrue(state.is_complete())
        result = validate_schedule(problem, schedule)
        self.assertTrue(result.is_valid, result.errors)

    def test_backtrack_end_to_end(self):
        problem = build_problem(get_backtrack_data())
        schedule, state, stats = run_problem(problem)

        self.assertIsNotNone(schedule)
        self.assertTrue(state.is_complete())
        result = validate_schedule(problem, schedule)
        self.assertTrue(result.is_valid, result.errors)
        self.assertGreater(stats.backtracks, 0)

    def test_impossible_problem_returns_none_and_clean_state(self):
        problem = build_problem(get_impossible_data())
        schedule, state, stats = run_problem(problem)

        self.assertIsNone(schedule)
        self.assertFalse(state.is_complete())
        self.assertEqual(state.assigned, {})
        self.assertGreater(stats.backtracks, 0)

    def test_empty_problem_is_trivially_valid(self):
        problem = build_problem({
            "cohorts": [],
            "groups": [],
            "courses": [],
            "instructors": [],
            "rooms": [],
            "sessions": [],
        })
        schedule, state, _ = run_problem(problem)
        self.assertEqual(schedule, {})
        self.assertTrue(state.is_complete())
        self.assertTrue(validate_schedule(problem, schedule).is_valid)


if __name__ == "__main__":
    unittest.main()
