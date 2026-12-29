from ..models.time_slot import TIME_SLOTS


def get_sample_data():
    return {
        "cohorts": [
            {"id": "Y4-AI", "year": 4, "specialization": "AI"}
        ],

        "groups": [
            {"id": "Y4-AI-G1", "cohort_id": "Y4-AI"}
        ],

        "courses": [
            {
                "id": "C01",
                "name": "Search Algorithms",
                "cohort_ids": ["Y4-AI"]
            }
        ],

        "instructors": [
            {"id": "I01", "name": "Dr. Basel"}
        ],

        "rooms": [
            {"id": "H01", "name": "Hall 1", "room_type": "Hall"},
            {"id": "L01", "name": "Lab 1", "room_type": "Lab"}
        ],

        "sessions": [
            {
                "id": "S01",
                "course_id": "C01",
                "instructor_id": "I01",
                "kind": "theory",
                "batches": ["Y4-AI"],
                "duration": 3
            },
            {
                "id": "S02",
                "course_id": "C01",
                "instructor_id": "I01",
                "kind": "lab",
                "batches": ["Y4-AI"],
                "duration": 2,
                "group": "Y4-AI-G1"
            }
        ]
    }


def get_easy_data():
    return get_sample_data()


def get_medium_data():
    data = get_sample_data()

    data["groups"].append({
        "id": "Y4-AI-G2",
        "cohort_id": "Y4-AI"
    })

    data["courses"].append({
        "id": "C02",
        "name": "Database",
        "cohort_ids": ["Y4-AI"]
    })

    data["instructors"].append({
        "id": "I02",
        "name": "Dr. Ahmad"
    })

    data["sessions"].extend([
        {
            "id": "S03",
            "course_id": "C01",
            "instructor_id": "I01",
            "kind": "lab",
            "batches": ["Y4-AI"],
            "duration": 2,
            "group": "Y4-AI-G2"
        },
        {
            "id": "S04",
            "course_id": "C02",
            "instructor_id": "I02",
            "kind": "theory",
            "batches": ["Y4-AI"],
            "duration": 3
        },
        {
            "id": "S05",
            "course_id": "C02",
            "instructor_id": "I02",
            "kind": "lab",
            "batches": ["Y4-AI"],
            "duration": 2,
            "group": "Y4-AI-G1"
        },
        {
            "id": "S06",
            "course_id": "C02",
            "instructor_id": "I02",
            "kind": "lab",
            "batches": ["Y4-AI"],
            "duration": 2,
            "group": "Y4-AI-G2"
        }
    ])

    return data


def get_hard_data():

    data = {
        "cohorts": [],
        "groups": [],
        "courses": [],
        "instructors": [],
        "rooms": [],
        "sessions": []
    }

    for i in range(1, 4):
        data["rooms"].append({
            "id": f"H{i}",
            "name": f"Hall {i}",
            "room_type": "Hall"
        })

        data["rooms"].append({
            "id": f"L{i}",
            "name": f"Lab {i}",
            "room_type": "Lab"
        })

    for specialization in ["AI", "SE", "NET"]:
        for year in [4, 5]:

            cohort_id = f"Y{year}-{specialization}"
            instructor_id = f"I-{cohort_id}"

            data["cohorts"].append({
                "id": cohort_id,
                "year": year,
                "specialization": specialization
            })

            if year == 4:
                days = ["Sun", "Mon"]
            else:
                days = ["Tue", "Wed"]

            data["instructors"].append({
                "id": instructor_id,
                "name": f"Dr. {cohort_id}",
                "availability": {
                    day: list(TIME_SLOTS)
                    for day in days
                }
            })

            for g in range(1, 3):
                data["groups"].append({
                    "id": f"{cohort_id}-G{g}",
                    "cohort_id": cohort_id
                })

            for c in range(1, 3):

                course_id = f"{cohort_id}-C{c}"

                data["courses"].append({
                    "id": course_id,
                    "name": f"Course {course_id}",
                    "cohort_ids": [cohort_id]
                })

                data["sessions"].append({
                    "id": f"{course_id}-T",
                    "course_id": course_id,
                    "instructor_id": instructor_id,
                    "kind": "theory",
                    "batches": [cohort_id],
                    "duration": 3
                })

                for g in range(1, 3):
                    data["sessions"].append({
                        "id": f"{course_id}-P{g}",
                        "course_id": course_id,
                        "instructor_id": instructor_id,
                        "kind": "lab",
                        "batches": [cohort_id],
                        "duration": 2,
                        "group": f"{cohort_id}-G{g}"
                    })

    return data


def get_impossible_data():
    data = get_sample_data()

    data["instructors"][0]["availability"] = {
        "Sun": [510, 570, 630]
    }

    return data


def get_backtrack_data():
    """Solvable problem that forces DFS to backtrack.

    Dr. Basel is available on Sunday only, with a gap at 12:30 (750):
    08:30-12:30 and 13:30-16:30. He teaches a 3h theory and two 2h labs of
    the same group, so the labs cannot overlap. If the theory is placed at
    08:30 or 09:30, the two labs no longer fit. DFS tries those first and
    must backtrack before it places the theory at 13:30.
    """
    data = get_sample_data()

    data["courses"].append({
        "id": "C02",
        "name": "Database",
        "cohort_ids": ["Y4-AI"]
    })

    data["instructors"][0]["availability"] = {
        "Sun": [510, 570, 630, 690, 810, 870, 930]
    }

    data["sessions"].append({
        "id": "S03",
        "course_id": "C02",
        "instructor_id": "I01",
        "kind": "lab",
        "batches": ["Y4-AI"],
        "duration": 2,
        "group": "Y4-AI-G1"
    })

    return data