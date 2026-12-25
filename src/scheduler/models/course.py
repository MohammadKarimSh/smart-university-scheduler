from dataclasses import dataclass


@dataclass
class Course:
    id: str
    name: str
    cohort_ids: list[str]