from dataclasses import dataclass
from enum import Enum


class SessionType(Enum):
    THEORY = "Theory"
    PRACTICAL = "Practical"


@dataclass(frozen=True)
class Session:
    id: str
    course_id: str
    instructor_id: str
    session_type: SessionType
    duration: int
    group_id: str | None = None