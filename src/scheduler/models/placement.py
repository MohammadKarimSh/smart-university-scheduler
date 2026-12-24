from dataclasses import dataclass
from .time_slot import Day


@dataclass(frozen=True)
class Placement:
    day: Day
    start_slot: int
    room_id: str