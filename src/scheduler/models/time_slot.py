from enum import Enum


class Day(str, Enum):
    SUNDAY = "Sun"
    MONDAY = "Mon"
    TUESDAY = "Tue"
    WEDNESDAY = "Wed"
    THURSDAY = "Thu"


START_TIME = 510
END_TIME = 1050
SLOT_DURATION = 60

TIME_SLOTS = list(
    range(START_TIME, END_TIME, SLOT_DURATION)
)