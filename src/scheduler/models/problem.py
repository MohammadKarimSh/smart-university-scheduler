from dataclasses import dataclass

from .student_group import Cohort, Group
from .course import Course
from .instructor import Instructor
from .room import Room
from .session import Session


@dataclass
class Problem:
    cohorts: list[Cohort]
    groups: list[Group]
    courses: list[Course]
    instructors: list[Instructor]
    rooms: list[Room]
    sessions: list[Session]