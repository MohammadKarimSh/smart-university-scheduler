from dataclasses import dataclass


@dataclass
class Cohort:
    id: str
    year: int
    specialization: str


@dataclass
class Group:
    id: str
    cohort_id: str