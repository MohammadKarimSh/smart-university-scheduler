import os
import sys
import unittest
from dataclasses import dataclass, field
from typing import Optional

# make "src" importable without pytest.ini
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src")))

from scheduler.constraints.time_constraints import is_valid_time, DAY_START
from scheduler.constraints.student_constraints import (
    can_assign_for_students, validate_student_rules,
)


# Temporary stand-ins until Member 1 / Member 5 code is merged
@dataclass(eq=False)
class _S:
    id: str
    kind: str
    batches: list
    group: Optional[str] = None
    duration: int = 2


def S(id, kind, batches, group=None, duration=2):
    """Accepts one batch ("Y4") or several (["Y4-AI", "Y4-SE"])."""
    if isinstance(batches, str):
        batches = [batches]
    return _S(id, kind, batches, group, duration)


@dataclass
class P:
    day: str
    start: int
    room: str = "R1"


@dataclass
class State:
    assigned: dict = field(default_factory=dict)


def t(h, m=0):
    return h * 60 + m


class TestTimeRules(unittest.TestCase):
    def test_valid_time(self):
        self.assertTrue(is_valid_time(S("a", "theory", "Y4"), P("Sun", DAY_START)))

    def test_friday_rejected(self):
        self.assertFalse(is_valid_time(S("a", "theory", "Y4"), P("Fri", DAY_START)))

    def test_before_start_rejected(self):
        self.assertFalse(is_valid_time(S("a", "theory", "Y4"), P("Sun", t(8))))

    def test_not_slot_aligned_rejected(self):
        self.assertFalse(is_valid_time(S("a", "theory", "Y4"), P("Sun", t(9))))

    def test_ends_after_1730_rejected(self):
        self.assertFalse(is_valid_time(S("a", "theory", "Y4", duration=3), P("Sun", t(15, 30))))

    def test_ends_exactly_1730_ok(self):
        self.assertTrue(is_valid_time(S("a", "theory", "Y4", duration=2), P("Sun", t(15, 30))))

    def test_bad_duration_rejected(self):
        self.assertFalse(is_valid_time(S("a", "theory", "Y4", duration=1), P("Sun", DAY_START)))


class TestStudentRules(unittest.TestCase):
    def test_two_theory_same_batch_conflict(self):
        a, b = S("a", "theory", "Y4"), S("b", "theory", "Y4")
        st = State({a: P("Sun", t(8, 30))})
        self.assertFalse(can_assign_for_students(b, P("Sun", t(9, 30)), st))

    def test_theory_lab_same_batch_conflict(self):
        a, b = S("a", "theory", "Y4"), S("b", "lab", "Y4", "G1")
        st = State({a: P("Sun", t(8, 30))})
        self.assertFalse(can_assign_for_students(b, P("Sun", t(8, 30)), st))

    def test_labs_same_group_conflict(self):
        a, b = S("a", "lab", "Y4", "G1"), S("b", "lab", "Y4", "G1")
        st = State({a: P("Mon", t(10, 30))})
        self.assertFalse(can_assign_for_students(b, P("Mon", t(10, 30)), st))

    def test_labs_different_groups_allowed(self):
        a, b = S("a", "lab", "Y4", "G1"), S("b", "lab", "Y4", "G2")
        st = State({a: P("Mon", t(10, 30))})
        self.assertTrue(can_assign_for_students(b, P("Mon", t(10, 30)), st))

    def test_different_batches_allowed(self):
        a, b = S("a", "theory", "Y4"), S("b", "theory", "Y5")
        st = State({a: P("Sun", t(8, 30))})
        self.assertTrue(can_assign_for_students(b, P("Sun", t(8, 30)), st))

    def test_back_to_back_allowed(self):
        a, b = S("a", "theory", "Y4"), S("b", "theory", "Y4")
        st = State({a: P("Sun", t(8, 30))})  # 8:30-10:30
        self.assertTrue(can_assign_for_students(b, P("Sun", t(10, 30)), st))


class TestSharedCourses(unittest.TestCase):
    def test_shared_theory_blocks_both_specializations(self):
        shared = S("shared", "theory", ["Y4-AI", "Y4-SE"])
        se_only = S("se", "theory", "Y4-SE")
        st = State({shared: P("Sun", t(8, 30))})
        self.assertFalse(can_assign_for_students(se_only, P("Sun", t(8, 30)), st))

    def test_shared_theory_blocks_lab_of_one_specialization(self):
        shared = S("shared", "theory", ["Y4-AI", "Y4-SE"])
        ai_lab = S("lab", "lab", "Y4-AI", "AI-G1")
        st = State({shared: P("Sun", t(8, 30))})
        self.assertFalse(can_assign_for_students(ai_lab, P("Sun", t(9, 30)), st))

    def test_shared_theory_allows_other_specialization(self):
        shared = S("shared", "theory", ["Y4-AI", "Y4-SE"])
        net = S("net", "theory", "Y4-NET")
        st = State({shared: P("Sun", t(8, 30))})
        self.assertTrue(can_assign_for_students(net, P("Sun", t(8, 30)), st))


class TestValidator(unittest.TestCase):
    def test_validator_finds_conflict(self):
        a, b = S("a", "theory", "Y4"), S("b", "theory", "Y4")
        errs = validate_student_rules({a: P("Sun", t(8, 30)), b: P("Sun", t(9, 30))})
        self.assertEqual(len(errs), 1)

    def test_validator_clean_schedule(self):
        a, b = S("a", "theory", "Y4"), S("b", "lab", "Y4", "G1")
        self.assertEqual(validate_student_rules({a: P("Sun", t(8, 30)), b: P("Sun", t(10, 30))}), [])


if __name__ == "__main__":
    unittest.main()
