"""Interactive local web UI for the Smart University Scheduler.

Uses only the Python standard library (http.server) and calls the real project
modules (loader, ScheduleState, dfs.solve, validate_schedule) without modifying
any existing algorithm or core files.

Usage (from project root):
    PowerShell:
        $env:PYTHONPATH="src"; python -m scheduler.visualization.web_app
    CMD / Bash:
        PYTHONPATH=src python -m scheduler.visualization.web_app
"""

from __future__ import annotations

import argparse
import json
import threading
import time
import tracemalloc
import webbrowser
from dataclasses import replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from ..algorithms.dfs import SearchStats, solve
from ..core.schedule_state import ScheduleState
from ..data.loader import build_problem, load_problem
from ..data.sample_data import (
    get_backtrack_data,
    get_easy_data,
    get_hard_data,
    get_impossible_data,
    get_medium_data,
    get_sample_data,
)
from ..validation.schedule_validator import validate_schedule

BUILTIN_DATASETS: dict[str, tuple[str, str, Any]] = {
    "easy": ("سهل (Easy)", "مستوى سهل", get_easy_data),
    "medium": ("متوسط (Medium)", "مستوى متوسط", get_medium_data),
    "hard": ("صعب (Hard - 36 جلسة)", "مستوى صعب", get_hard_data),
    "backtrack": ("اختبار التراجع (Backtrack)", "تحدّي تراجع", get_backtrack_data),
    "impossible": ("حالة مستحيلة (Impossible)", "مستحيل الحل", get_impossible_data),
    "sample": ("نموذج بسيط (Sample)", "تجريبي", get_sample_data),
}

DAY_ORDER = ["Sun", "Mon", "Tue", "Wed", "Thu"]

ALL_CONSTRAINT_KEYS = (
    "student_conflict",
    "instructor_conflict",
    "room_conflict",
    "instructor_availability",
    "room_availability",
)


def _find_data_dirs() -> list[Path]:
    candidates = [
        Path(__file__).resolve().parents[3] / "data",
        Path.cwd() / "data",
    ]
    seen: set[Path] = set()
    result: list[Path] = []
    for path in candidates:
        resolved = path.resolve()
        if resolved not in seen and resolved.is_dir():
            seen.add(resolved)
            result.append(resolved)
    return result


def discover_json_datasets() -> dict[str, Path]:
    found: dict[str, Path] = {}
    for data_dir in _find_data_dirs():
        for json_file in sorted(data_dir.glob("*.json")):
            key = f"file:{json_file.name}"
            if key not in found:
                found[key] = json_file
    return found


def list_datasets() -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for key, json_path in discover_json_datasets().items():
        if json_path.name == "fite_y4_y5_full_timetable.json":
            label = "الجدول الجامعي الكامل (السنة 4 و 5 — ذكاء + برمجيات + شبكات)"
            tag = "واقعي شامل"
        else:
            label = f"ملف محلي: {json_path.name}"
            tag = "ملف JSON"
        items.append({"id": key, "label": label, "tag": tag, "source": "json"})

    for key, (label, tag, _fn) in BUILTIN_DATASETS.items():
        items.append({"id": key, "label": label, "tag": tag, "source": "builtin"})
    return items


def load_dataset_problem(dataset_id: str) -> tuple[Any, str]:
    if dataset_id.startswith("file:"):
        files = discover_json_datasets()
        if dataset_id not in files:
            raise FileNotFoundError(f"الملف غير موجود: {dataset_id}")
        json_path = files[dataset_id]
        label = (
            "الجدول الجامعي الكامل (السنة 4 و 5)"
            if json_path.name == "fite_y4_y5_full_timetable.json"
            else json_path.name
        )
        return load_problem(str(json_path)), label

    if dataset_id in BUILTIN_DATASETS:
        label, _tag, factory = BUILTIN_DATASETS[dataset_id]
        return build_problem(factory()), label

    raise ValueError(f"مسألة غير معروفة: {dataset_id}")


def _fmt_time(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _day_value(day: Any) -> str:
    return day.value if hasattr(day, "value") else str(day)


def summarize_problem(problem: Any, label: str) -> dict[str, Any]:
    cohorts_by_id = {c.id: c for c in problem.cohorts}
    session_counts_by_cohort: dict[str, int] = {c.id: 0 for c in problem.cohorts}
    for s in problem.sessions:
        for b in s.batches:
            if b in session_counts_by_cohort:
                session_counts_by_cohort[b] += 1

    return {
        "label": label,
        "total_sessions": len(problem.sessions),
        "theory_sessions": sum(1 for s in problem.sessions if s.kind == "theory"),
        "lab_sessions": sum(1 for s in problem.sessions if s.kind == "lab"),
        "years": sorted({c.year for c in problem.cohorts}),
        "cohorts": [
            {
                "id": c.id,
                "year": c.year,
                "specialization": c.specialization,
                "sessions_count": session_counts_by_cohort.get(c.id, 0),
            }
            for c in problem.cohorts
        ],
        "sessions_brief": [
            {
                "id": s.id,
                "kind": s.kind,
                "batches": list(s.batches),
                "years": sorted(
                    {cohorts_by_id[b].year for b in s.batches if b in cohorts_by_id}
                ),
            }
            for s in problem.sessions
        ],
    }


def filter_problem(
    problem: Any,
    year: int | None = None,
    cohort_id: str | None = None,
) -> Any:
    if year is None and not cohort_id:
        return problem

    selected_cohorts = [
        c
        for c in problem.cohorts
        if (year is None or c.year == year)
        and (not cohort_id or c.id == cohort_id)
    ]
    selected_cohort_ids = {c.id for c in selected_cohorts}

    selected_groups = [
        g for g in problem.groups if g.cohort_id in selected_cohort_ids
    ]
    selected_group_ids = {g.id for g in selected_groups}

    filtered_sessions = []
    for s in problem.sessions:
        kept_batches = [b for b in s.batches if b in selected_cohort_ids]
        if not kept_batches:
            continue
        if s.kind == "lab" and s.group not in selected_group_ids:
            continue
        filtered_sessions.append(replace(s, batches=kept_batches))

    used_course_ids = {s.course_id for s in filtered_sessions}
    filtered_courses = []
    for c in problem.courses:
        if c.id not in used_course_ids:
            continue
        kept_cids = [cid for cid in c.cohort_ids if cid in selected_cohort_ids]
        if kept_cids:
            filtered_courses.append(replace(c, cohort_ids=kept_cids))

    return replace(
        problem,
        cohorts=selected_cohorts,
        groups=selected_groups,
        courses=filtered_courses,
        sessions=filtered_sessions,
    )


def build_checks(constraints: dict[str, bool]) -> list[Any] | None:
    if all(constraints.get(k, True) for k in ALL_CONSTRAINT_KEYS):
        return None

    checks: list[Any] = []

    if constraints.get("student_conflict", True):
        def check_students(session: Any, placement: Any, state: Any) -> bool:
            s_end = placement.start + session.duration * 60
            s_batches = set(session.batches)
            for other, op in state.assigned.items():
                if other is session:
                    continue
                if not (s_batches & set(other.batches)):
                    continue
                if (
                    session.kind == "lab"
                    and other.kind == "lab"
                    and session.group != other.group
                ):
                    continue
                o_end = op.start + other.duration * 60
                if (
                    _day_value(placement.day) == _day_value(op.day)
                    and placement.start < o_end
                    and op.start < s_end
                ):
                    return False
            return True

        checks.append(check_students)

    if constraints.get("room_availability", True):
        def check_room_avail(session: Any, placement: Any, state: Any) -> bool:
            room = next(
                (r for r in state.problem.rooms if r.id == placement.room), None
            )
            if room is None or room.availability is None:
                return True
            slots = set(range(placement.start, placement.start + session.duration * 60, 60))
            day_str = _day_value(placement.day)
            avail_slots = set()
            for d_key, d_slots in room.availability.items():
                if _day_value(d_key) == day_str:
                    avail_slots = set(d_slots)
                    break
            return slots <= avail_slots

        checks.append(check_room_avail)

    if constraints.get("instructor_availability", True):
        def check_inst_avail(session: Any, placement: Any, state: Any) -> bool:
            inst = next(
                (i for i in state.problem.instructors if i.id == session.instructor_id),
                None,
            )
            if inst is None or inst.availability is None:
                return True
            slots = set(range(placement.start, placement.start + session.duration * 60, 60))
            day_str = _day_value(placement.day)
            avail_slots = set()
            for d_key, d_slots in inst.availability.items():
                if _day_value(d_key) == day_str:
                    avail_slots = set(d_slots)
                    break
            return slots <= avail_slots

        checks.append(check_inst_avail)

    if constraints.get("instructor_conflict", True) or constraints.get("room_conflict", True):
        check_inst = constraints.get("instructor_conflict", True)
        check_room = constraints.get("room_conflict", True)

        def check_res_conflict(session: Any, placement: Any, state: Any) -> bool:
            s_end = placement.start + session.duration * 60
            s_day = _day_value(placement.day)
            for other, op in state.assigned.items():
                if other.id == session.id:
                    continue
                if _day_value(op.day) != s_day:
                    continue
                o_end = op.start + other.duration * 60
                if placement.start < o_end and op.start < s_end:
                    if check_inst and session.instructor_id == other.instructor_id:
                        return False
                    if check_room and placement.room == op.room:
                        return False
            return True

        checks.append(check_res_conflict)

    return checks


def solve_and_serialize(
    problem: Any,
    label: str,
    constraints: dict[str, bool] | None = None,
) -> dict[str, Any]:
    active_constraints = {
        k: (constraints.get(k, True) if constraints is not None else True)
        for k in ALL_CONSTRAINT_KEYS
    }
    relaxed_keys = [k for k, v in active_constraints.items() if not v]
    custom_checks = build_checks(active_constraints)

    state = ScheduleState(problem)
    stats = SearchStats()

    tracemalloc.start()
    start_ts = time.perf_counter()
    try:
        schedule = solve(problem, stats=stats, state=state, checks=custom_checks)
        elapsed_ms = (time.perf_counter() - start_ts) * 1000.0
        _current_mem, peak_mem = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    peak_kb = peak_mem / 1024.0

    courses_by_id = {c.id: c for c in problem.courses}
    instructors_by_id = {i.id: i for i in problem.instructors}
    rooms_by_id = {r.id: r for r in problem.rooms}
    cohorts_by_id = {c.id: c for c in problem.cohorts}

    sessions_payload: list[dict[str, Any]] = []
    is_valid = False
    validation_errors: list[str] = []

    if schedule is not None:
        validation = validate_schedule(problem, schedule)
        is_valid = bool(validation.is_valid)
        validation_errors = [str(err) for err in validation.errors]

        day_idx = {d: idx for idx, d in enumerate(DAY_ORDER)}
        for session_obj, placement in schedule.items():
            day_str = _day_value(placement.day)
            start_min = int(placement.start)
            end_min = start_min + int(session_obj.duration) * 60
            course = courses_by_id.get(session_obj.course_id)
            instructor = instructors_by_id.get(session_obj.instructor_id)
            room = rooms_by_id.get(placement.room)
            years = sorted(
                {
                    cohorts_by_id[b].year
                    for b in session_obj.batches
                    if b in cohorts_by_id
                }
            )
            sessions_payload.append(
                {
                    "id": session_obj.id,
                    "course_id": session_obj.course_id,
                    "course_name": course.name if course else session_obj.course_id,
                    "kind": session_obj.kind,
                    "duration": session_obj.duration,
                    "batches": list(session_obj.batches),
                    "years": years,
                    "group": session_obj.group,
                    "instructor_id": session_obj.instructor_id,
                    "instructor_name": (
                        instructor.name if instructor else session_obj.instructor_id
                    ),
                    "room_id": placement.room,
                    "room_name": room.name if room else placement.room,
                    "room_type": (
                        room.room_type.value
                        if room and hasattr(room.room_type, "value")
                        else ""
                    ),
                    "day": day_str,
                    "start": start_min,
                    "end": end_min,
                    "time_label": f"{_fmt_time(start_min)} - {_fmt_time(end_min)}",
                }
            )

        sessions_payload.sort(
            key=lambda item: (
                day_idx.get(item["day"], 99),
                item["start"],
                item["room_name"],
                item["id"],
            )
        )

    return {
        "label": label,
        "solved": schedule is not None,
        "is_valid": is_valid,
        "relaxed_constraints": relaxed_keys,
        "validation_errors": validation_errors,
        "stats": {
            "total_sessions": len(problem.sessions),
            "theory_sessions": sum(1 for s in problem.sessions if s.kind == "theory"),
            "lab_sessions": sum(1 for s in problem.sessions if s.kind == "lab"),
            "generated": stats.generated,
            "expanded": stats.expanded,
            "backtracks": stats.backtracks,
            "elapsed_ms": round(elapsed_ms, 2),
            "peak_kb": round(peak_kb, 1),
        },
        "meta": {
            "cohorts": [
                {
                    "id": c.id,
                    "year": c.year,
                    "specialization": c.specialization,
                }
                for c in problem.cohorts
            ],
            "groups": [
                {"id": g.id, "cohort_id": g.cohort_id} for g in problem.groups
            ],
            "instructors": [
                {"id": i.id, "name": i.name} for i in problem.instructors
            ],
            "rooms": [
                {
                    "id": r.id,
                    "name": r.name,
                    "room_type": (
                        r.room_type.value
                        if hasattr(r.room_type, "value")
                        else str(r.room_type)
                    ),
                }
                for r in problem.rooms
            ],
        },
        "sessions": sessions_payload,
    }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Smart University Scheduler — عارض الجدول الجامعي</title>
<style>
  :root {
    --bg: #0b1020;
    --bg-elev: #121933;
    --bg-card: #172042;
    --border: rgba(148, 163, 184, 0.16);
    --text: #f1f5f9;
    --muted: #94a3b8;
    --cyan: #22d3ee;
    --cyan-soft: rgba(34, 211, 238, 0.14);
    --purple: #a78bfa;
    --purple-soft: rgba(167, 139, 250, 0.15);
    --gold: #fbbf24;
    --gold-soft: rgba(251, 191, 36, 0.14);
    --green: #34d399;
    --green-soft: rgba(52, 211, 153, 0.14);
    --red: #fb7185;
    --red-soft: rgba(251, 113, 133, 0.14);
    --grid-line: rgba(148, 163, 184, 0.12);
    --hour-h: 74px;
    --radius: 14px;
    --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
  }
  body.light {
    --bg: #f4f7fb;
    --bg-elev: #ffffff;
    --bg-card: #f8fafc;
    --border: rgba(15, 23, 42, 0.11);
    --text: #0f172a;
    --muted: #475569;
    --cyan: #0891b2;
    --cyan-soft: rgba(8, 145, 178, 0.11);
    --purple: #7c3aed;
    --purple-soft: rgba(124, 58, 237, 0.11);
    --gold: #d97706;
    --gold-soft: rgba(217, 119, 6, 0.12);
    --green: #059669;
    --green-soft: rgba(5, 150, 105, 0.11);
    --red: #e11d48;
    --red-soft: rgba(225, 29, 72, 0.11);
    --grid-line: rgba(15, 23, 42, 0.08);
    --shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Segoe UI", Tahoma, Arial, sans-serif;
    background: radial-gradient(circle at top left, rgba(34,211,238,0.08), transparent 45%),
                radial-gradient(circle at top right, rgba(167,139,250,0.08), transparent 45%),
                var(--bg);
    color: var(--text);
    min-height: 100vh;
  }
  .container {
    max-width: 1480px;
    margin: 0 auto;
    padding: 20px 22px 44px;
  }
  header {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    margin-bottom: 18px;
    padding: 18px 22px;
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
  }
  .brand h1 {
    margin: 0;
    font-size: 1.35rem;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .badge-algo {
    font-size: 0.75rem;
    padding: 3px 10px;
    border-radius: 999px;
    background: var(--cyan-soft);
    color: var(--cyan);
    border: 1px solid rgba(34, 211, 238, 0.35);
    font-weight: 600;
  }
  .brand p {
    margin: 4px 0 0;
    color: var(--muted);
    font-size: 0.88rem;
  }
  .header-actions {
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
  }
  .panel {
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 18px 20px;
    margin-bottom: 16px;
    box-shadow: var(--shadow);
  }
  .panel-title {
    margin: 0 0 14px;
    font-size: 1.02rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }
  .step-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--cyan-soft);
    color: var(--cyan);
    font-size: 0.8rem;
    font-weight: 700;
    margin-left: 8px;
  }
  .setup-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 14px;
    margin-bottom: 16px;
  }
  .setup-box {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 15px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .setup-box h3 {
    margin: 0;
    font-size: 0.9rem;
    color: var(--text);
    display: flex;
    align-items: center;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  label {
    font-size: 0.78rem;
    color: var(--muted);
    font-weight: 600;
  }
  select, input[type="file"], button {
    font-family: inherit;
    font-size: 0.9rem;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--bg-elev);
    color: var(--text);
    padding: 9px 12px;
    outline: none;
    transition: border-color .15s, transform .12s, background .15s;
  }
  select:focus, button:focus { border-color: var(--cyan); }
  button {
    cursor: pointer;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
  }
  button:hover { border-color: var(--cyan); }
  button:active { transform: translateY(1px); }
  .btn-primary {
    background: linear-gradient(135deg, #06b6d4, #6366f1);
    color: #fff;
    border: none;
    padding: 11px 24px;
    font-size: 0.95rem;
  }
  .btn-primary:hover { filter: brightness(1.08); }
  .btn-secondary {
    background: var(--bg-card);
    color: var(--text);
  }
  .btn-upload {
    position: relative;
    overflow: hidden;
    background: var(--purple-soft);
    color: var(--purple);
    border-color: rgba(167, 139, 250, 0.35);
    width: 100%;
  }
  .btn-upload input[type="file"] {
    position: absolute;
    inset: 0;
    opacity: 0;
    cursor: pointer;
    padding: 0;
  }

  .constraints-list {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(225px, 1fr));
    gap: 9px;
  }
  .c-item {
    display: flex;
    align-items: flex-start;
    gap: 9px;
    padding: 9px 11px;
    border-radius: 10px;
    background: var(--bg-elev);
    border: 1px solid var(--border);
    cursor: pointer;
    transition: border-color .15s;
  }
  .c-item:hover { border-color: var(--cyan); }
  .c-item input[type="checkbox"] {
    margin-top: 3px;
    width: 16px;
    height: 16px;
    accent-color: var(--cyan);
    cursor: pointer;
  }
  .c-item span {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 0.82rem;
    color: var(--text);
    font-weight: 600;
  }
  .c-item small {
    font-size: 0.72rem;
    color: var(--muted);
    font-weight: 400;
  }

  .setup-footer {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding-top: 14px;
    border-top: 1px solid var(--border);
  }
  .preview-pill {
    font-size: 0.84rem;
    color: var(--cyan);
    background: var(--cyan-soft);
    border: 1px solid rgba(34, 211, 238, 0.3);
    padding: 7px 13px;
    border-radius: 999px;
    font-weight: 600;
  }
  .link-btn {
    background: transparent;
    border: none;
    color: var(--cyan);
    padding: 2px 6px;
    font-size: 0.78rem;
  }
  .link-btn:hover { text-decoration: underline; }

  #resultsSection { display: none; }
  #resultsSection.visible { display: block; }

  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin-bottom: 16px;
  }
  .kpi {
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 13px 15px;
    box-shadow: var(--shadow);
  }
  .kpi .k-label { font-size: 0.76rem; color: var(--muted); margin-bottom: 6px; }
  .kpi .k-val { font-size: 1.32rem; font-weight: 700; font-variant-numeric: tabular-nums; }
  .kpi .k-sub { font-size: 0.74rem; color: var(--muted); margin-top: 3px; }
  .status-ok { color: var(--green); }
  .status-warn { color: var(--gold); }
  .status-fail { color: var(--red); }
  .accent-cyan { color: var(--cyan); }
  .accent-purple { color: var(--purple); }
  .accent-gold { color: var(--gold); }

  .banner {
    display: none;
    padding: 14px 18px;
    border-radius: var(--radius);
    margin-bottom: 16px;
    font-weight: 600;
    border: 1px solid;
    font-size: 0.9rem;
  }
  .banner.show { display: block; }
  .banner.error { background: var(--red-soft); color: var(--red); border-color: rgba(251, 113, 133, 0.4); }
  .banner.warn { background: var(--gold-soft); color: var(--gold); border-color: rgba(251, 191, 36, 0.4); }
  .banner.ok { background: var(--green-soft); color: var(--green); border-color: rgba(52, 211, 153, 0.35); }

  .filters-row {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: end;
  }
  .filters-row .field { min-width: 145px; flex: 1 1 150px; }
  .view-tabs {
    display: inline-flex;
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 3px;
    gap: 4px;
  }
  .view-tabs button {
    border: none;
    background: transparent;
    padding: 6px 12px;
    font-size: 0.84rem;
    color: var(--muted);
  }
  .view-tabs button.active { background: var(--cyan-soft); color: var(--cyan); }
  .legend {
    display: flex;
    gap: 14px;
    align-items: center;
    flex-wrap: wrap;
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px solid var(--border);
    font-size: 0.82rem;
    color: var(--muted);
  }
  .dot {
    width: 11px; height: 11px; border-radius: 3px;
    display: inline-block; margin-left: 5px; vertical-align: middle;
  }
  .dot.theory { background: var(--cyan); }
  .dot.lab { background: var(--purple); }
  .filter-summary { margin-right: auto; font-weight: 600; color: var(--text); }

  .grid-wrap {
    overflow-x: auto;
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
  }
  .timetable-grid {
    display: grid;
    grid-template-columns: 82px repeat(5, minmax(210px, 1fr));
    min-width: 1140px;
  }
  .day-header {
    padding: 13px 10px;
    text-align: center;
    font-weight: 700;
    font-size: 0.94rem;
    border-bottom: 1px solid var(--border);
    border-right: 1px solid var(--border);
    background: var(--bg-card);
  }
  .day-header small { display: block; font-size: 0.72rem; color: var(--muted); font-weight: 500; margin-top: 2px; }
  .time-col {
    position: relative;
    height: calc(var(--hour-h) * 9);
    background: var(--bg-card);
    border-left: 1px solid var(--border);
  }
  .time-slot-label {
    height: var(--hour-h);
    border-bottom: 1px solid var(--grid-line);
    padding: 6px 8px;
    font-size: 0.76rem;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .day-col {
    position: relative;
    height: calc(var(--hour-h) * 9);
    border-right: 1px solid var(--border);
    background: repeating-linear-gradient(
      to bottom,
      transparent 0,
      transparent calc(var(--hour-h) - 1px),
      var(--grid-line) calc(var(--hour-h) - 1px),
      var(--grid-line) var(--hour-h)
    );
  }
  .session-card {
    position: absolute;
    border-radius: 10px;
    padding: 7px 8px;
    overflow: hidden;
    cursor: pointer;
    border: 1px solid;
    transition: transform .14s, box-shadow .14s;
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 0.76rem;
    line-height: 1.3;
  }
  .session-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.42);
    z-index: 30 !important;
  }
  .session-card.theory {
    background: linear-gradient(155deg, rgba(34,211,238,0.20), rgba(59,130,246,0.14));
    border-color: rgba(34, 211, 238, 0.55);
    border-right: 4px solid var(--cyan);
  }
  .session-card.lab {
    background: linear-gradient(155deg, rgba(167,139,250,0.22), rgba(251,191,36,0.10));
    border-color: rgba(167, 139, 250, 0.55);
    border-right: 4px solid var(--purple);
  }
  body.light .session-card.theory {
    background: linear-gradient(155deg, rgba(8,145,178,0.14), rgba(59,130,246,0.09));
  }
  body.light .session-card.lab {
    background: linear-gradient(155deg, rgba(124,58,237,0.14), rgba(217,119,6,0.08));
  }
  .card-top { display: flex; justify-content: space-between; align-items: center; gap: 4px; }
  .card-title { font-weight: 700; font-size: 0.80rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .card-pill { font-size: 0.66rem; padding: 1px 6px; border-radius: 6px; font-weight: 700; white-space: nowrap; }
  .theory .card-pill { background: var(--cyan-soft); color: var(--cyan); }
  .lab .card-pill { background: var(--purple-soft); color: var(--purple); }
  .card-meta { color: var(--muted); font-size: 0.71rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .card-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: auto; }
  .tag { font-size: 0.66rem; padding: 1px 5px; border-radius: 5px; background: rgba(15, 23, 42, 0.35); color: var(--text); }
  body.light .tag { background: rgba(15, 23, 42, 0.08); }

  .table-wrap {
    display: none;
    overflow-x: auto;
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
  }
  table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
  th, td { padding: 11px 13px; text-align: right; border-bottom: 1px solid var(--border); }
  th { background: var(--bg-card); color: var(--muted); font-size: 0.78rem; font-weight: 700; }
  tr:hover td { background: rgba(148, 163, 184, 0.06); }

  .modal-backdrop {
    display: none; position: fixed; inset: 0;
    background: rgba(2, 6, 23, 0.7); backdrop-filter: blur(4px);
    z-index: 100; align-items: center; justify-content: center; padding: 16px;
  }
  .modal-backdrop.open { display: flex; }
  .modal {
    background: var(--bg-elev); border: 1px solid var(--border);
    border-radius: var(--radius); max-width: 480px; width: 100%;
    padding: 20px 22px; box-shadow: var(--shadow);
  }
  .modal h3 { margin: 0 0 12px; font-size: 1.1rem; }
  .detail-list { display: grid; grid-template-columns: 120px 1fr; gap: 8px 12px; font-size: 0.88rem; margin-bottom: 16px; }
  .detail-list .dl-k { color: var(--muted); font-weight: 600; }
  .empty-state { padding: 46px 20px; text-align: center; color: var(--muted); font-size: 0.96rem; }

  @media print {
    header .header-actions, .setup-panel, .filters-panel { display: none !important; }
    body { background: #fff; color: #000; }
  }
</style>
</head>
<body>
<div class="container">
  <header>
    <div class="brand">
      <h1>
        عارض الجدول الجامعي الذكي
        <span class="badge-algo">DFS + Backtracking</span>
      </h1>
      <p>حدّد مستوى الصعوبة والسنة والدفعة والقيود أولاً، ثم شغّل الخوارزمية لعرض الجدول</p>
    </div>
    <div class="header-actions">
      <button id="themeBtn" class="btn-secondary">الوضع الفاتح</button>
      <button onclick="window.print()" class="btn-secondary">طباعة الجدول</button>
    </div>
  </header>

  <section class="panel setup-panel">
    <div class="panel-title">
      <span>إعداد المسألة قبل التشغيل</span>
      <span id="previewPill" class="preview-pill">جارٍ تحميل البيانات...</span>
    </div>

    <div class="setup-grid">
      <div class="setup-box">
        <h3><span class="step-badge">1</span>مستوى الصعوبة / مصدر البيانات</h3>
        <div class="field">
          <label for="datasetSelect">اختر المسألة أو مستوى الصعوبة</label>
          <select id="datasetSelect"></select>
        </div>
        <button class="btn-upload" type="button">
          أو ارفع ملف JSON مخصّص
          <input id="jsonUpload" type="file" accept=".json,application/json" />
        </button>
        <small id="customFileHint" style="color:var(--purple);display:none;"></small>
      </div>

      <div class="setup-box">
        <h3><span class="step-badge">2</span>السنة الدراسية والدفعة</h3>
        <div class="field">
          <label for="setupYear">السنة الدراسية</label>
          <select id="setupYear">
            <option value="">جميع السنوات</option>
          </select>
        </div>
        <div class="field">
          <label for="setupCohort">الدفعة / الاختصاص</label>
          <select id="setupCohort">
            <option value="">جميع الدفعات</option>
          </select>
        </div>
      </div>
    </div>

    <div class="setup-box" style="margin-bottom:16px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
        <h3><span class="step-badge">3</span>القيود الصلبة المفعّلة أثناء البحث</h3>
        <div>
          <button id="enableAllConstraints" type="button" class="link-btn">تفعيل جميع القيود</button>
          <span style="color:var(--muted)">|</span>
          <button id="disableAllConstraints" type="button" class="link-btn">إلغاء الكل (للتجربة)</button>
        </div>
      </div>
      <div class="constraints-list">
        <label class="c-item">
          <input type="checkbox" id="c_student_conflict" checked />
          <span>منع تعارض الطلاب<small>عدم تداخل جلسات نفس الدفعة أو الفئة</small></span>
        </label>
        <label class="c-item">
          <input type="checkbox" id="c_instructor_conflict" checked />
          <span>منع تعارض المدرّسين<small>لا يدرّس الدكتور/المعيد جلستين بوقت واحد</small></span>
        </label>
        <label class="c-item">
          <input type="checkbox" id="c_room_conflict" checked />
          <span>منع تعارض القاعات والمخابر<small>لا تشغل جلستان نفس المدرج أو المخبر</small></span>
        </label>
        <label class="c-item">
          <input type="checkbox" id="c_instructor_availability" checked />
          <span>توافر الدكاترة والمعيدين<small>الالتزام بأيام وساعات تواجد المدرّسين</small></span>
        </label>
        <label class="c-item">
          <input type="checkbox" id="c_room_availability" checked />
          <span>توافر المدرجات والمخابر<small>الالتزام بأوقات إتاحة القاعات والمخابر</small></span>
        </label>
      </div>
    </div>

    <div class="setup-footer">
      <div style="font-size:0.84rem;color:var(--muted);">
        تستدعي الخوارزمية <code>dfs.solve</code> مباشرة على الإعدادات المختارة ثم تفحص الناتج بـ <code>validate_schedule</code>.
      </div>
      <button id="runBtn" class="btn-primary">توليد الجدول الآن (تشغيل DFS)</button>
    </div>
  </section>

  <div id="statusBanner" class="banner"></div>

  <div id="resultsSection">
    <section class="kpi-grid">
      <div class="kpi">
        <div class="k-label">حالة الحل والتحقق</div>
        <div id="kpiStatus" class="k-val">—</div>
        <div id="kpiLabel" class="k-sub">—</div>
      </div>
      <div class="kpi">
        <div class="k-label">إجمالي الجلسات</div>
        <div id="kpiSessions" class="k-val accent-cyan">0</div>
        <div id="kpiBreakdown" class="k-sub">نظري: 0 | عملي: 0</div>
      </div>
      <div class="kpi">
        <div class="k-label">العقد المولّدة (generated)</div>
        <div id="kpiGenerated" class="k-val">0</div>
        <div class="k-sub">إسنادات مقبولة بالقيود</div>
      </div>
      <div class="kpi">
        <div class="k-label">العقد الموسّعة (expanded)</div>
        <div id="kpiExpanded" class="k-val accent-purple">0</div>
        <div class="k-sub">استدعاءات backtrack</div>
      </div>
      <div class="kpi">
        <div class="k-label">التراجعات (backtracks)</div>
        <div id="kpiBacktracks" class="k-val accent-gold">0</div>
        <div class="k-sub">حالات التراجع الفعلي</div>
      </div>
      <div class="kpi">
        <div class="k-label">الزمن والذاكرة</div>
        <div id="kpiPerf" class="k-val">0 ms</div>
        <div id="kpiMem" class="k-sub">الذروة: 0 KB</div>
      </div>
    </section>

    <section class="panel filters-panel">
      <div class="filters-row">
        <div class="field">
          <label for="fGroup">فلترة حسب الفئة العملية</label>
          <select id="fGroup"><option value="">الكل</option></select>
        </div>
        <div class="field">
          <label for="fKind">نوع الجلسة</label>
          <select id="fKind">
            <option value="">الكل (نظري + عملي)</option>
            <option value="theory">نظري فقط (مدرجات)</option>
            <option value="lab">عملي فقط (مخابر)</option>
          </select>
        </div>
        <div class="field">
          <label for="fInstructor">المدرّس (دكتور / معيد)</label>
          <select id="fInstructor"><option value="">الكل</option></select>
        </div>
        <div class="field">
          <label for="fRoom">المدرج / المخبر</label>
          <select id="fRoom"><option value="">الكل</option></select>
        </div>
        <button id="resetFiltersBtn" class="btn-secondary">إعادة ضبط الفلاتر</button>
        <div class="view-tabs">
          <button id="tabGrid" class="active" type="button">شبكة أسبوعية</button>
          <button id="tabTable" type="button">جدول تفصيلي</button>
        </div>
      </div>
      <div class="legend">
        <span><i class="dot theory"></i>محاضرة نظرية (3 ساعات — مدرج)</span>
        <span><i class="dot lab"></i>جلسة عملية (ساعتان — مخبر)</span>
        <span id="filterSummary" class="filter-summary"></span>
      </div>
    </section>

    <div id="gridView" class="grid-wrap">
      <div id="timetableGrid" class="timetable-grid"></div>
    </div>

    <div id="tableView" class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>اليوم</th>
            <th>الوقت</th>
            <th>المقرر</th>
            <th>النوع</th>
            <th>الدفعة</th>
            <th>الفئة</th>
            <th>المدرّس</th>
            <th>القاعة / المخبر</th>
          </tr>
        </thead>
        <tbody id="tableBody"></tbody>
      </table>
    </div>
  </div>
</div>

<div id="detailModal" class="modal-backdrop">
  <div class="modal">
    <h3 id="mTitle">تفاصيل الجلسة</h3>
    <div id="mDetails" class="detail-list"></div>
    <button id="mClose" class="btn-primary" style="width:100%">إغلاق</button>
  </div>
</div>

<script>
const DAYS = [
  { key: "Sun", ar: "الأحد" },
  { key: "Mon", ar: "الاثنين" },
  { key: "Tue", ar: "الثلاثاء" },
  { key: "Wed", ar: "الأربعاء" },
  { key: "Thu", ar: "الخميس" },
];
const DAY_AR = Object.fromEntries(DAYS.map(d => [d.key, d.ar]));
const CONSTRAINT_KEYS = [
  "student_conflict",
  "instructor_conflict",
  "room_conflict",
  "instructor_availability",
  "room_availability",
];
const START_MIN = 510;
const HOURS_COUNT = 9;
const HOUR_H = 74;

let currentPreview = null;
let customJsonPayload = null;
let customJsonName = null;
let currentPayload = null;
let currentView = "grid";

const el = id => document.getElementById(id);

function fmtMin(m) {
  const h = String(Math.floor(m / 60)).padStart(2, "0");
  const mm = String(m % 60).padStart(2, "0");
  return `${h}:${mm}`;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&" + "amp;")
    .replace(/</g, "&" + "lt;")
    .replace(/>/g, "&" + "gt;")
    .replace(/"/g, "&" + "quot;");
}

function getSelectedConstraints() {
  const obj = {};
  for (const k of CONSTRAINT_KEYS) {
    obj[k] = el(`c_${k}`).checked;
  }
  return obj;
}

async function init() {
  const resp = await fetch("/api/datasets");
  const datasets = await resp.json();
  const sel = el("datasetSelect");
  sel.innerHTML = datasets.map(d =>
    `<option value="${escapeHtml(d.id)}">[${escapeHtml(d.tag)}] ${escapeHtml(d.label)}</option>`
  ).join("");

  if (datasets.length > 0) {
    await loadPreviewForDataset();
  }
}

async function loadPreviewForDataset() {
  customJsonPayload = null;
  customJsonName = null;
  el("customFileHint").style.display = "none";

  const datasetId = el("datasetSelect").value;
  el("previewPill").textContent = "جارٍ معاينة المسألة...";
  try {
    const resp = await fetch(`/api/preview?dataset=${encodeURIComponent(datasetId)}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "تعذر تحميل بيانات المسألة");
    applyPreview(data);
  } catch (err) {
    showBanner(err.message, "error");
  }
}

async function loadPreviewForCustomJson(file) {
  if (!file) return;
  try {
    const text = await file.text();
    const parsed = JSON.parse(text);
    const resp = await fetch(`/api/preview-json?name=${encodeURIComponent(file.name)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: text,
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "ملف JSON غير صالح");
    customJsonPayload = parsed;
    customJsonName = file.name;
    el("customFileHint").textContent = `الملف المخصّص المحدّد: ${file.name}`;
    el("customFileHint").style.display = "block";
    applyPreview(data);
    showBanner("", "");
  } catch (err) {
    showBanner(`خطأ في ملف JSON: ${err.message}`, "error");
  } finally {
    el("jsonUpload").value = "";
  }
}

function applyPreview(preview) {
  currentPreview = preview;
  const yearSel = el("setupYear");
  yearSel.innerHTML = `<option value="">جميع السنوات (${preview.years.join(" و ")})</option>` +
    preview.years.map(y => `<option value="${y}">السنة ${y}</option>`).join("");
  updateCohortDropdown();
}

function updateCohortDropdown() {
  if (!currentPreview) return;
  const selectedYear = el("setupYear").value;
  const cohorts = currentPreview.cohorts.filter(c => !selectedYear || String(c.year) === selectedYear);
  const cohortSel = el("setupCohort");
  cohortSel.innerHTML = `<option value="">جميع الدفعات (${cohorts.length})</option>` +
    cohorts.map(c =>
      `<option value="${escapeHtml(c.id)}">${escapeHtml(c.id)} — ${escapeHtml(c.specialization)} (${c.sessions_count} جلسة)</option>`
    ).join("");
  updatePreviewSummary();
}

function updatePreviewSummary() {
  if (!currentPreview) return;
  const selectedYear = el("setupYear").value;
  const selectedCohort = el("setupCohort").value;

  const matching = currentPreview.sessions_brief.filter(s => {
    if (selectedYear && !s.years.includes(Number(selectedYear))) return false;
    if (selectedCohort && !s.batches.includes(selectedCohort)) return false;
    return true;
  });
  const th = matching.filter(s => s.kind === "theory").length;
  const lb = matching.filter(s => s.kind === "lab").length;
  const activeCount = Object.values(getSelectedConstraints()).filter(Boolean).length;

  el("previewPill").textContent =
    `جاهز للتشغيل: ${matching.length} جلسة (${th} نظري · ${lb} عملي) | ${activeCount}/5 قيود مفعّلة`;
}

async function runSolver() {
  setLoading(true);
  try {
    const body = {
      dataset: el("datasetSelect").value,
      year: el("setupYear").value ? Number(el("setupYear").value) : null,
      cohort: el("setupCohort").value || null,
      constraints: getSelectedConstraints(),
      custom_data: customJsonPayload,
      custom_name: customJsonName,
    };
    const resp = await fetch("/api/solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "فشل تشغيل الخوارزمية");
    applyResult(data);
    el("resultsSection").classList.add("visible");
    el("resultsSection").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    showBanner(err.message, "error");
  } finally {
    setLoading(false);
  }
}

function setLoading(loading) {
  const btn = el("runBtn");
  btn.disabled = loading;
  btn.textContent = loading ? "جارٍ البحث بالخوارزمية..." : "توليد الجدول الآن (تشغيل DFS)";
}

function showBanner(msg, type) {
  const b = el("statusBanner");
  if (!msg) {
    b.className = "banner";
    b.textContent = "";
    return;
  }
  b.className = `banner show ${type}`;
  b.textContent = msg;
}

function applyResult(data) {
  currentPayload = data;
  const st = data.stats;

  el("kpiSessions").textContent = st.total_sessions;
  el("kpiBreakdown").textContent = `نظري: ${st.theory_sessions} | عملي: ${st.lab_sessions}`;
  el("kpiGenerated").textContent = st.generated;
  el("kpiExpanded").textContent = st.expanded;
  el("kpiBacktracks").textContent = st.backtracks;
  el("kpiPerf").textContent = `${st.elapsed_ms} ms`;
  el("kpiMem").textContent = `الذروة: ${st.peak_kb} KB`;
  el("kpiLabel").textContent = data.label;

  const kStatus = el("kpiStatus");
  const relaxed = data.relaxed_constraints || [];

  if (!data.solved) {
    kStatus.textContent = "لا يوجد حل";
    kStatus.className = "k-val status-fail";
    showBanner("اكتشفت خوارزمية DFS أن هذه المسألة مستحيلة الحل بالقيود المفعّلة حالياً.", "error");
  } else if (relaxed.length > 0 && !data.is_valid) {
    kStatus.textContent = "بقيود مخفّفة";
    kStatus.className = "k-val status-warn";
    showBanner(
      `تم التوليد بتعطيل ${relaxed.length} قيود. ملاحظة من المدقّق المستقل: يوجد ${data.validation_errors.length} مخالفة للقيود المعطّلة.`,
      "warn"
    );
  } else if (!data.is_valid) {
    kStatus.textContent = "فشل التحقق";
    kStatus.className = "k-val status-fail";
    showBanner("أخطاء في المدقّق المستقل: " + data.validation_errors.join(" | "), "error");
  } else {
    kStatus.textContent = "صالح 100%";
    kStatus.className = "k-val status-ok";
    showBanner(`تم توليد جدول صالح بدون أي تعارض (اجتاز validate_schedule بنجاح) خلال ${st.elapsed_ms} مللي ثانية.`, "ok");
  }

  populateDisplayFilters(data.meta);
  renderCurrentView();
}

function populateDisplayFilters(meta) {
  fillSelect("fGroup", meta.groups.map(g => ({ v: g.id, t: g.id })), "الكل");
  fillSelect("fInstructor", meta.instructors.map(i => ({ v: i.id, t: i.name })), "الكل");
  fillSelect("fRoom", meta.rooms.map(r => ({ v: r.id, t: `${r.name} (${r.room_type})` })), "الكل");
  el("fKind").value = "";
}

function fillSelect(id, options, defaultText) {
  const s = el(id);
  s.innerHTML = `<option value="">${defaultText}</option>` +
    options.map(o => `<option value="${escapeHtml(o.v)}">${escapeHtml(o.t)}</option>`).join("");
}

function getFilteredSessions() {
  if (!currentPayload || !currentPayload.solved) return [];
  const group = el("fGroup").value;
  const kind = el("fKind").value;
  const instructor = el("fInstructor").value;
  const room = el("fRoom").value;

  const groupCohortMap = Object.fromEntries(
    (currentPayload.meta.groups || []).map(g => [g.id, g.cohort_id])
  );

  return currentPayload.sessions.filter(s => {
    if (group) {
      const targetCohort = groupCohortMap[group];
      if (s.kind === "lab") {
        if (s.group !== group) return false;
      } else {
        if (!targetCohort || !s.batches.includes(targetCohort)) return false;
      }
    }
    if (kind && s.kind !== kind) return false;
    if (instructor && s.instructor_id !== instructor) return false;
    if (room && s.room_id !== room) return false;
    return true;
  });
}

function layoutDayEvents(events) {
  const sorted = [...events].sort((a, b) => a.start - b.start || b.end - a.end);
  const clusters = [];
  let currentCluster = [];
  let clusterEnd = -1;

  for (const ev of sorted) {
    if (currentCluster.length === 0 || ev.start < clusterEnd) {
      currentCluster.push(ev);
      clusterEnd = Math.max(clusterEnd, ev.end);
    } else {
      clusters.push(currentCluster);
      currentCluster = [ev];
      clusterEnd = ev.end;
    }
  }
  if (currentCluster.length) clusters.push(currentCluster);

  const placed = [];
  for (const cluster of clusters) {
    const colEnds = [];
    const items = [];
    for (const ev of cluster) {
      let col = colEnds.findIndex(endMin => endMin <= ev.start);
      if (col === -1) {
        col = colEnds.length;
        colEnds.push(ev.end);
      } else {
        colEnds[col] = ev.end;
      }
      items.push({ ev, col });
    }
    const totalCols = Math.max(1, colEnds.length);
    for (const it of items) {
      placed.push({ ...it, totalCols });
    }
  }
  return placed;
}

function renderCurrentView() {
  const sessions = getFilteredSessions();
  const total = currentPayload ? currentPayload.sessions.length : 0;
  el("filterSummary").textContent = currentPayload && currentPayload.solved
    ? `عرض ${sessions.length} من أصل ${total} جلسة`
    : "لا توجد جلسات للعرض";

  if (currentView === "grid") {
    el("gridView").style.display = "block";
    el("tableView").style.display = "none";
    renderGrid(sessions);
  } else {
    el("gridView").style.display = "none";
    el("tableView").style.display = "block";
    renderTable(sessions);
  }
}

function renderGrid(sessions) {
  const grid = el("timetableGrid");
  if (!currentPayload || !currentPayload.solved) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1 / -1">لا يوجد جدول متاح لهذه المسألة.</div>`;
    return;
  }

  let html = `<div class="day-header">الوقت<small>08:30 - 17:30</small></div>`;
  for (const d of DAYS) {
    const count = sessions.filter(s => s.day === d.key).length;
    html += `<div class="day-header">${d.ar}<small>${d.key} · ${count} جلسات</small></div>`;
  }

  html += `<div class="time-col">`;
  for (let h = 0; h < HOURS_COUNT; h++) {
    const t1 = START_MIN + h * 60;
    const t2 = t1 + 60;
    html += `<div class="time-slot-label"><strong>${fmtMin(t1)}</strong><span>${fmtMin(t2)}</span></div>`;
  }
  html += `</div>`;

  for (const d of DAYS) {
    const daySessions = sessions.filter(s => s.day === d.key);
    const laid = layoutDayEvents(daySessions);
    html += `<div class="day-col">`;
    for (const { ev, col, totalCols } of laid) {
      const topPx = ((ev.start - START_MIN) / 60) * HOUR_H + 3;
      const heightPx = ((ev.end - ev.start) / 60) * HOUR_H - 6;
      const widthPct = 100 / totalCols;
      const rightPct = col * widthPct;
      const kindAr = ev.kind === "theory" ? "نظري" : "عملي";
      const targetLabel = ev.group ? ev.group : ev.batches.join(" + ");

      html += `
        <div class="session-card ${ev.kind}"
             data-sid="${escapeHtml(ev.id)}"
             style="top:${topPx}px; height:${heightPx}px; right:calc(${rightPct}% + 3px); width:calc(${widthPct}% - 6px); z-index:${10 + col}">
          <div class="card-top">
            <span class="card-title" title="${escapeHtml(ev.course_name)}">${escapeHtml(ev.course_name)}</span>
            <span class="card-pill">${kindAr}</span>
          </div>
          <div class="card-meta">${escapeHtml(ev.time_label)} · ${escapeHtml(ev.room_name)}</div>
          <div class="card-meta">${escapeHtml(ev.instructor_name)}</div>
          <div class="card-tags">
            <span class="tag">${escapeHtml(targetLabel)}</span>
          </div>
        </div>
      `;
    }
    html += `</div>`;
  }

  grid.innerHTML = html;
  grid.querySelectorAll(".session-card").forEach(card => {
    card.addEventListener("click", () => {
      const s = sessions.find(x => x.id === card.dataset.sid);
      if (s) openModal(s);
    });
  });
}

function renderTable(sessions) {
  const tbody = el("tableBody");
  if (!sessions.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="empty-state">لا توجد جلسات مطابقة للفلاتر الحالية.</td></tr>`;
    return;
  }
  tbody.innerHTML = sessions.map(s => `
    <tr>
      <td><strong>${DAY_AR[s.day] || s.day}</strong> (${s.day})</td>
      <td style="font-variant-numeric:tabular-nums">${escapeHtml(s.time_label)}</td>
      <td><strong>${escapeHtml(s.course_name)}</strong> <small style="color:var(--muted)">(${escapeHtml(s.id)})</small></td>
      <td><span class="card-pill" style="background:${s.kind==='theory'?'var(--cyan-soft)':'var(--purple-soft)'};color:${s.kind==='theory'?'var(--cyan)':'var(--purple)'}">${s.kind==='theory'?'نظري':'عملي'}</span></td>
      <td>${escapeHtml(s.batches.join(", "))}</td>
      <td>${escapeHtml(s.group || "الدفعة كاملة")}</td>
      <td>${escapeHtml(s.instructor_name)}</td>
      <td>${escapeHtml(s.room_name)}</td>
    </tr>
  `).join("");
}

function openModal(s) {
  el("mTitle").textContent = `${s.course_name} (${s.id})`;
  el("mDetails").innerHTML = `
    <div class="dl-k">نوع الجلسة</div><div>${s.kind === "theory" ? "محاضرة نظرية (مدرج)" : "جلسة عملية (مخبر)"}</div>
    <div class="dl-k">اليوم والوقت</div><div>${DAY_AR[s.day] || s.day} — ${escapeHtml(s.time_label)} (${s.duration} ساعات)</div>
    <div class="dl-k">القاعة / المخبر</div><div>${escapeHtml(s.room_name)} (${escapeHtml(s.room_id)})</div>
    <div class="dl-k">المدرّس</div><div>${escapeHtml(s.instructor_name)}</div>
    <div class="dl-k">الدفعة / الدفعات</div><div>${escapeHtml(s.batches.join(" ، "))}</div>
    <div class="dl-k">الفئة</div><div>${escapeHtml(s.group || "الدفعة كاملة (نظري)")}</div>
  `;
  el("detailModal").classList.add("open");
}

el("datasetSelect").addEventListener("change", loadPreviewForDataset);
el("jsonUpload").addEventListener("change", e => loadPreviewForCustomJson(e.target.files[0]));
el("setupYear").addEventListener("change", updateCohortDropdown);
el("setupCohort").addEventListener("change", updatePreviewSummary);
CONSTRAINT_KEYS.forEach(k => el(`c_${k}`).addEventListener("change", updatePreviewSummary));
el("enableAllConstraints").addEventListener("click", () => {
  CONSTRAINT_KEYS.forEach(k => el(`c_${k}`).checked = true);
  updatePreviewSummary();
});
el("disableAllConstraints").addEventListener("click", () => {
  CONSTRAINT_KEYS.forEach(k => el(`c_${k}`).checked = false);
  updatePreviewSummary();
});
el("runBtn").addEventListener("click", runSolver);

["fGroup", "fKind", "fInstructor", "fRoom"].forEach(id => {
  el(id).addEventListener("change", renderCurrentView);
});
el("resetFiltersBtn").addEventListener("click", () => {
  ["fGroup", "fKind", "fInstructor", "fRoom"].forEach(id => el(id).value = "");
  renderCurrentView();
});
el("tabGrid").addEventListener("click", () => {
  currentView = "grid";
  el("tabGrid").classList.add("active");
  el("tabTable").classList.remove("active");
  renderCurrentView();
});
el("tabTable").addEventListener("click", () => {
  currentView = "table";
  el("tabTable").classList.add("active");
  el("tabGrid").classList.remove("active");
  renderCurrentView();
});
el("mClose").addEventListener("click", () => el("detailModal").classList.remove("open"));
el("detailModal").addEventListener("click", e => {
  if (e.target.id === "detailModal") el("detailModal").classList.remove("open");
});
el("themeBtn").addEventListener("click", () => {
  const isLight = document.body.classList.toggle("light");
  el("themeBtn").textContent = isLight ? "الوضع الداكن" : "الوضع الفاتح";
});

init();
</script>
</body>
</html>
"""


class SchedulerRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        print(f"[web_app] {self.address_string()} - {format % args}")

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str, status: int = HTTPStatus.OK) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Any:
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length).decode("utf-8")
        return json.loads(raw_body) if raw_body else {}

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path in ("/", "/index.html"):
            self._send_html(HTML_PAGE)
            return

        if parsed.path == "/api/datasets":
            self._send_json(list_datasets())
            return

        if parsed.path == "/api/preview":
            params = parse_qs(parsed.query)
            dataset_id = params.get("dataset", ["easy"])[0]
            try:
                problem, label = load_dataset_problem(dataset_id)
                self._send_json(summarize_problem(problem, label))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/api/preview-json":
            params = parse_qs(parsed.query)
            name = params.get("name", ["uploaded.json"])[0]
            try:
                data = self._read_json_body()
                problem = build_problem(data)
                self._send_json(summarize_problem(problem, f"ملف مرفوع: {name}"))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if parsed.path == "/api/solve":
            try:
                payload = self._read_json_body()
                custom_data = payload.get("custom_data")
                if custom_data is not None:
                    problem = build_problem(custom_data)
                    label = f"ملف مرفوع: {payload.get('custom_name') or 'custom.json'}"
                else:
                    dataset_id = payload.get("dataset", "easy")
                    problem, label = load_dataset_problem(dataset_id)

                year = payload.get("year")
                cohort = payload.get("cohort")
                filtered = filter_problem(
                    problem,
                    year=int(year) if year is not None else None,
                    cohort_id=str(cohort) if cohort else None,
                )

                scope_parts = [label]
                if year is not None:
                    scope_parts.append(f"السنة {year}")
                if cohort:
                    scope_parts.append(str(cohort))
                full_label = " · ".join(scope_parts)

                constraints = payload.get("constraints")
                result = solve_and_serialize(filtered, full_label, constraints)
                self._send_json(result)
            except Exception as exc:
                self._send_json(
                    {"error": f"حدث خطأ أثناء الحل: {exc}"},
                    status=HTTPStatus.BAD_REQUEST,
                )
            return

        self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)


def serve(host: str = "127.0.0.1", port: int = 8000, open_browser: bool = True) -> None:
    server = ThreadingHTTPServer((host, port), SchedulerRequestHandler)
    url = f"http://{host}:{port}"
    print(f"Smart University Scheduler UI is running at: {url}")
    print("Press Ctrl+C to stop the server.")

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the interactive local web UI for the timetable scheduler."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open the web browser automatically",
    )
    args = parser.parse_args(argv)
    serve(host=args.host, port=args.port, open_browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())