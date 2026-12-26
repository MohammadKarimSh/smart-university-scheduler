from dataclasses import dataclass


@dataclass(frozen=True, eq=False)
class Session:
    id: str
    course_id: str
    instructor_id: str
    kind: str
    batches: list[str]
    duration: int
    group: str | None = None