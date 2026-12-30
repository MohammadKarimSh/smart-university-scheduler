from dataclasses import dataclass


@dataclass(frozen=True)
class Placement:
    day: str
    start: int
    room: str