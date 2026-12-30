"""
Member 2 — Time rules (days, working hours, slots, durations).
"""

WORK_DAYS = ("Sun", "Mon", "Tue", "Wed", "Thu")
DAY_START = 8 * 60 + 30     # 08:30
DAY_END = 17 * 60 + 30      # 17:30 , 5:30
SLOT = 60                   # one-hour slots
ALLOWED_DURATIONS = (2, 3)  # المدة المسموحة للجلسة

def end_of(session, placement) -> int:
    return placement.start + session.duration * 60

def is_valid_time(session, placement) -> bool:
    if placement.day not in WORK_DAYS:
        return False
    if session.duration not in ALLOWED_DURATIONS:
        return False
    if placement.start < DAY_START or (placement.start - DAY_START) % SLOT != 0:
        return False
    return end_of(session, placement) <= DAY_END

def overlaps(s1, p1, s2, p2) -> bool:
    if p1.day != p2.day:
        return False
    return p1.start < end_of(s2, p2) and p2.start < end_of(s1, p1)