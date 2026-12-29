"""Member 5: benchmark DFS on the sample problems.

Run from the project root:
    PYTHONPATH=src python3 benchmarks/benchmark_dfs.py
"""

import argparse
import os
import sys
import time
import tracemalloc

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")),
)

from scheduler.algorithms.dfs import SearchStats, solve
from scheduler.core.schedule_state import ScheduleState
from scheduler.data.loader import build_problem
from scheduler.data.sample_data import (
    get_backtrack_data,
    get_easy_data,
    get_hard_data,
    get_impossible_data,
    get_medium_data,
)
from scheduler.validation.schedule_validator import validate_schedule

DATASETS = {
    "easy": get_easy_data,
    "medium": get_medium_data,
    "hard": get_hard_data,
    "backtrack": get_backtrack_data,
    "impossible": get_impossible_data,
}


def measure(name, data):
    problem = build_problem(data())
    state = ScheduleState(problem)
    stats = SearchStats()

    tracemalloc.start()
    started = time.perf_counter()
    schedule = solve(problem, stats=stats, state=state)

    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    valid = (
        validate_schedule(problem, schedule).is_valid
        if schedule is not None else None
    )

    return {
        "problem": name,
        "sessions": len(problem.sessions),
        "found": schedule is not None,
        "valid": valid,
        "time_s": round(elapsed, 4),
        "peak_kb": round(peak / 1024, 2),
        "generated": stats.generated,
        "expanded": stats.expanded,
        "backtracks": stats.backtracks,
    }


def print_table(rows):
    headers = list(rows[0].keys())
    data = [[str(row[h]) for h in headers] for row in rows]
    widths = [
        max(len(headers[i]), *(len(r[i]) for r in data))
        for i in range(len(headers))
    ]
    print(" | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))))
    print("-+-".join("-" * widths[i] for i in range(len(headers))))
    for row in data:
        print(" | ".join(row[i].ljust(widths[i]) for i in range(len(headers))))


def main():
    parser = argparse.ArgumentParser(description="Benchmark DFS scheduler.")
    parser.add_argument(
        "--datasets",
        nargs="+",
        choices=list(DATASETS),
        default=list(DATASETS),
    )
    args = parser.parse_args()

    rows = [measure(name, DATASETS[name]) for name in args.datasets]
    print_table(rows)


if __name__ == "__main__":
    main()
