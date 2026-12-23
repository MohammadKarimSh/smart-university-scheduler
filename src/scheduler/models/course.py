from dataclasses import dataclass


@dataclass
class Course:
    id: str
    name: str
    cohort_id: str