from ..models.problem import Problem
from ..models.placement import Placement
from ..models.time_slot import Day


def format_slot(slot: int) -> str:
    minutes = 8 * 60 + 30 + slot * 60

    hours = minutes // 60
    minutes = minutes % 60

    return f"{hours:02d}:{minutes:02d}"


def format_timetable(
    problem: Problem,
    assignments: dict[str, Placement]
) -> str:

    courses = {
        course.id: course
        for course in problem.courses
    }

    instructors = {
        instructor.id: instructor
        for instructor in problem.instructors
    }

    rooms = {
        room.id: room
        for room in problem.rooms
    }

    sessions = {
        session.id: session
        for session in problem.sessions
    }

    rows = []

    for day in Day:

        for session_id, placement in assignments.items():

            if placement.day != day:
                continue

            session = sessions[session_id]
            course = courses[session.course_id]
            instructor = instructors[session.instructor_id]
            room = rooms[placement.room_id]

            start = format_slot(placement.start_slot)

            end = format_slot(
                placement.start_slot + session.duration
            )

            rows.append([
                day.value,
                f"{start} - {end}",
                course.name,
                session.session_type.value,
                course.cohort_id,
                session.group_id or "All",
                instructor.name,
                room.name
            ])

    headers = [
        "Day", "Time", "Course", "Type",
        "Cohort", "Group", "Instructor", "Room"
    ]

    all_rows = [headers] + rows

    widths = [
        max(len(row[i]) for row in all_rows)
        for i in range(len(headers))
    ]

    lines = []

    for row in all_rows:
        line = " | ".join(
            value.ljust(widths[i])
            for i, value in enumerate(row)
        )

        lines.append(line)

    return "\n".join(lines)