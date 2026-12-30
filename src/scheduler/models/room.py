from dataclasses import dataclass
from enum import Enum
from .time_slot import Day


class RoomType(Enum):
    HALL = "Hall"
    LAB = "Lab"


@dataclass
class Room:
    id: str
    name: str
    room_type: RoomType
    availability: dict[Day, set[int]] | None = None