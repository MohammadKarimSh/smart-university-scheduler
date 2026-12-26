from dataclasses import dataclass, field

@dataclass(frozen=True)
class Session:
    id: str
    course_id: str
    instructor_id: str
    kind: str
    batches: list[str]
    duration: int
    group: str | None = None
    batches: list[str] = field(hash=False)