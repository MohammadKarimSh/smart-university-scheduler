"""Member 5: entry point for the scheduler.

Usage:
    PYTHONPATH=src python3 -m scheduler.main
    PYTHONPATH=src python3 -m scheduler.main --dataset hard
    PYTHONPATH=src python3 -m scheduler.main --file data.json
"""

import argparse

from .algorithms.dfs import SearchStats, solve
from .core.schedule_state import ScheduleState
from .data.loader import build_problem, load_problem
from .data.sample_data import (
    get_backtrack_data,
    get_easy_data,
    get_hard_data,
    get_impossible_data,
    get_medium_data,
    get_sample_data,
)
from .validation.schedule_validator import validate_schedule
from .visualization.timetable_formatter import format_timetable

DATASETS = {
    "sample": get_sample_data,
    "easy": get_easy_data,
    "medium": get_medium_data,
    "hard": get_hard_data,
    "backtrack": get_backtrack_data,
    "impossible": get_impossible_data,
}


def run(problem):
    state = ScheduleState(problem)
    stats = SearchStats()
    schedule = solve(problem, stats=stats, state=state)
    return schedule, state, stats


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate a university timetable.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dataset", choices=list(DATASETS), default="sample")
    group.add_argument("--file", help="path to a JSON problem file")
    args = parser.parse_args(argv)

    if args.file:
        problem = load_problem(args.file)
        label = args.file
    else:
        problem = build_problem(DATASETS[args.dataset]())
        label = args.dataset

    schedule, state, stats = run(problem)

    print(f"Problem: {label}")
    print(
        f"Sessions: {len(problem.sessions)} | "
        f"generated: {stats.generated} | "
        f"expanded: {stats.expanded} | "
        f"backtracks: {stats.backtracks}"
    )

    if schedule is None:
        print("No valid schedule found.")
        return 1

    result = validate_schedule(problem, schedule)
    if not result.is_valid:
        print("Schedule failed independent validation:")
        for error in result.errors:
            print(f"  {error}")
        return 1

    print("Valid schedule:")
    print(format_timetable(problem, state.to_timetable_assignments()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
