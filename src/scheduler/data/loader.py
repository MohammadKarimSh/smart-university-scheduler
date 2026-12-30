import json

from ..models.student_group import Cohort, Group
from ..models.course import Course
from ..models.instructor import Instructor
from ..models.room import Room, RoomType
from ..models.session import Session
from ..models.time_slot import Day, TIME_SLOTS
from ..models.problem import Problem
from .sample_data import get_sample_data


def parse_availability(availability):
    if availability is None:
        return None

    return {
        Day(day): set(slots)
        for day, slots in availability.items()
    }


def validate_ids(items):
    ids = set()

    for item in items:
        if not isinstance(item.id, str) or not item.id.strip():
            raise ValueError("Invalid ID")

        if item.id in ids:
            raise ValueError(f"Duplicate ID: {item.id}")

        ids.add(item.id)

    return ids


def validate_problem(problem):

    cohort_ids = validate_ids(problem.cohorts)
    group_ids = validate_ids(problem.groups)
    course_ids = validate_ids(problem.courses)
    instructor_ids = validate_ids(problem.instructors)

    validate_ids(problem.rooms)
    validate_ids(problem.sessions)

    for cohort in problem.cohorts:
        if cohort.year not in (4, 5):
            raise ValueError("Invalid academic year")

    for group in problem.groups:
        if group.cohort_id not in cohort_ids:
            raise ValueError("Group has invalid cohort")

    for course in problem.courses:

        if not isinstance(course.cohort_ids, list) or not course.cohort_ids:
            raise ValueError("Course must have cohorts")

        for cohort_id in course.cohort_ids:
            if cohort_id not in cohort_ids:
                raise ValueError("Course has invalid cohort")

    courses = {
        course.id: course
        for course in problem.courses
    }

    groups = {
        group.id: group
        for group in problem.groups
    }

    for session in problem.sessions:

        if session.course_id not in course_ids:
            raise ValueError("Invalid course ID")

        if session.instructor_id not in instructor_ids:
            raise ValueError("Invalid instructor ID")

        if session.duration not in (2, 3):
            raise ValueError("Invalid session duration")

        if session.kind not in ("theory", "lab"):
            raise ValueError("Invalid session kind")

        if not isinstance(session.batches, list) or not session.batches:
            raise ValueError("Session must have batches")

        course = courses[session.course_id]

        for batch in session.batches:
            if batch not in course.cohort_ids:
                raise ValueError("Invalid session batch")

        if session.kind == "theory":

            if session.group is not None:
                raise ValueError("Theory cannot have a group")

        if session.kind == "lab":

            if session.group not in group_ids:
                raise ValueError("Invalid practical group")

            group = groups[session.group]

            if session.batches != [group.cohort_id]:
                raise ValueError(
                    "Group and session batch mismatch"
                )

    for resource in problem.instructors + problem.rooms:
        if resource.availability is not None:
            for slots in resource.availability.values():
                for slot in slots:
                    if type(slot) is not int or slot not in TIME_SLOTS:
                        raise ValueError("Invalid time slot")


def build_problem(data):

    cohorts = [
        Cohort(**item)
        for item in data["cohorts"]
    ]

    groups = [
        Group(**item)
        for item in data["groups"]
    ]

    courses = [
        Course(**item)
        for item in data["courses"]
    ]

    instructors = [
        Instructor(
            id=item["id"],
            name=item["name"],
            availability=parse_availability(
                item.get("availability")
            )
        )
        for item in data["instructors"]
    ]

    rooms = [
        Room(
            id=item["id"],
            name=item["name"],
            room_type=RoomType(item["room_type"]),
            availability=parse_availability(
                item.get("availability")
            )
        )
        for item in data["rooms"]
    ]

    sessions = [
        Session(
            id=item["id"],
            course_id=item["course_id"],
            instructor_id=item["instructor_id"],
            kind=item["kind"],
            batches=item["batches"],
            duration=item["duration"],
            group=item.get("group")
        )
        for item in data["sessions"]
    ]

    problem = Problem(
        cohorts=cohorts,
        groups=groups,
        courses=courses,
        instructors=instructors,
        rooms=rooms,
        sessions=sessions
    )

    validate_problem(problem)

    return problem


def load_problem(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return build_problem(data)


def load_sample_problem():
    data = get_sample_data()
    return build_problem(data)