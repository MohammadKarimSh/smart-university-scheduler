import unittest

from scheduler.data.loader import load_sample_problem
from scheduler.core.placement_generator import generate_placements
from scheduler.models.time_slot import Day, TIME_SLOTS, END_TIME
from scheduler.models.room import Room, RoomType


class TestPlacementGenerator(unittest.TestCase):

    def setUp(self):
        self.problem = load_sample_problem()
        self.theory = self.problem.sessions[0]
        self.practical = self.problem.sessions[1]
        self.rooms = self.problem.rooms

    def test_theory_count(self):
        placements = generate_placements(
            self.theory, self.rooms
        )

        self.assertEqual(len(placements), 35)

    def test_practical_count(self):
        placements = generate_placements(
            self.practical, self.rooms
        )

        self.assertEqual(len(placements), 40)

    def test_theory_room_type(self):
        placements = generate_placements(
            self.theory, self.rooms
        )

        for placement in placements:
            self.assertEqual(placement.room, "H01")

    def test_practical_room_type(self):
        placements = generate_placements(
            self.practical, self.rooms
        )

        for placement in placements:
            self.assertEqual(placement.room, "L01")

    def test_valid_time_slots(self):
        placements = generate_placements(
            self.theory, self.rooms
        )

        for placement in placements:

            self.assertIn(
                placement.start, TIME_SLOTS
            )

            self.assertLessEqual(
                placement.start + self.theory.duration * 60,
                END_TIME
            )

    def test_all_days(self):
        placements = generate_placements(
            self.theory, self.rooms
        )

        days = {placement.day for placement in placements}

        self.assertEqual(
            days,
            {day.value for day in Day}
        )

    def test_multiple_halls(self):
        rooms = self.rooms + [
            Room("H02", "Hall 2", RoomType.HALL)
        ]

        placements = generate_placements(
            self.theory, rooms
        )

        self.assertEqual(len(placements), 70)

    def test_no_matching_room(self):
        rooms = [
            Room("L02", "Lab 2", RoomType.LAB)
        ]

        placements = generate_placements(
            self.theory, rooms
        )

        self.assertEqual(placements, [])


if __name__ == "__main__":
    unittest.main()