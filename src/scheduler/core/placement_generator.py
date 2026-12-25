from ..models.time_slot import Day, TIME_SLOTS, END_TIME
from ..models.placement import Placement
from ..models.session import Session
from ..models.room import Room, RoomType


def generate_placements(
    session: Session,
    rooms: list[Room]
) -> list[Placement]:

    placements = []

    if session.kind == "theory":
        required_room_type = RoomType.HALL
    else:
        required_room_type = RoomType.LAB

    duration_minutes = session.duration * 60

    for day in Day:
        for start in TIME_SLOTS:

            if start + duration_minutes > END_TIME:
                continue

            for room in rooms:

                if room.room_type == required_room_type:
                    placement = Placement(
                        day=day.value,
                        start=start,
                        room=room.id
                    )

                    placements.append(placement)

    return placements