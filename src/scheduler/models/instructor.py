from dataclasses import dataclass
from .time_slot import Day


@dataclass
class Instructor:
    id: str
    name: str
    availability: dict[Day, set[int]] | None = None