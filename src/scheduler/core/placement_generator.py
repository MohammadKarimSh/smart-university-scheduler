from ..models.time_slot import Day
from ..models.placement import Placement
from ..models.session import Session, SessionType
from ..models.room import Room, RoomType


def generate_placements(
    session: Session,
    rooms: list[Room]
) -> list[Placement]:

    placements = []

    if session.session_type == SessionType.THEORY:
        required_room_type = RoomType.HALL
    else:
        required_room_type = RoomType.LAB

    for day in Day:
        for start_slot in range(9 - session.duration + 1):
            for room in rooms:

                if room.room_type == required_room_type:
                    placement = Placement(
                        day=day,
                        start_slot=start_slot,
                        room_id=room.id
                    )

                    placements.append(placement)

    return placements