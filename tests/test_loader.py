import unittest

from scheduler.data.loader import build_problem
from scheduler.data.sample_data import (
    get_sample_data,
    get_easy_data,
    get_medium_data,
    get_hard_data,
    get_impossible_data
)
from scheduler.models.problem import Problem
from scheduler.models.time_slot import Day


class TestLoader(unittest.TestCase):

    def test_load_sample(self):
        problem = build_problem(get_sample_data())

        self.assertIsInstance(problem, Problem)
        self.assertEqual(len(problem.sessions), 2)

    def test_easy_data(self):
        problem = build_problem(get_easy_data())

        self.assertEqual(len(problem.sessions), 2)

    def test_medium_data(self):
        problem = build_problem(get_medium_data())

        self.assertEqual(len(problem.sessions), 6)

    def test_hard_data(self):
        problem = build_problem(get_hard_data())

        self.assertEqual(len(problem.sessions), 36)

    def test_impossible_data(self):
        problem = build_problem(get_impossible_data())

        self.assertEqual(
            problem.instructors[0].availability[Day.SUNDAY],
            {510, 570, 630}
        )

    def test_duplicate_id(self):
        data = get_sample_data()

        data["instructors"].append(
            data["instructors"][0].copy()
        )

        with self.assertRaises(ValueError):
            build_problem(data)

    def test_invalid_duration(self):
        data = get_sample_data()

        data["sessions"][0]["duration"] = 5

        with self.assertRaises(ValueError):
            build_problem(data)

    def test_invalid_instructor(self):
        data = get_sample_data()

        data["sessions"][0]["instructor_id"] = "I999"

        with self.assertRaises(ValueError):
            build_problem(data)


if __name__ == "__main__":
    unittest.main()