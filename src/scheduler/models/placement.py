from dataclasses import dataclass


@dataclass
class Placement:
    day: str
    start: int
    room: str