
def get_sample_data():
    return {
        "cohorts": [
            {"id": "AI4", "year": 4, "specialization": "AI"}
        ],

        "groups": [
            {"id": "AI4-G1", "cohort_id": "AI4"}
        ],

        "courses": [
            {
                "id": "C01",
                "name": "Search Algorithms",
                "cohort_id": "AI4"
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
                "session_type": "Theory",
                "duration": 3
            },
            {
                "id": "S02",
                "course_id": "C01",
                "instructor_id": "I01",
                "session_type": "Practical",
                "duration": 2,
                "group_id": "AI4-G1"
            }
        ]
    }


def get_easy_data():
    return get_sample_data()


def get_medium_data():
    data = get_sample_data()

    data["groups"].append({
        "id": "AI4-G2",
        "cohort_id": "AI4"
    })

    data["courses"].append({
        "id": "C02",
        "name": "Database",
        "cohort_id": "AI4"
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
            "session_type": "Practical",
            "duration": 2,
            "group_id": "AI4-G2"
        },
        {
            "id": "S04",
            "course_id": "C02",
            "instructor_id": "I02",
            "session_type": "Theory",
            "duration": 3
        },
        {
            "id": "S05",
            "course_id": "C02",
            "instructor_id": "I02",
            "session_type": "Practical",
            "duration": 2,
            "group_id": "AI4-G1"
        },
        {
            "id": "S06",
            "course_id": "C02",
            "instructor_id": "I02",
            "session_type": "Practical",
            "duration": 2,
            "group_id": "AI4-G2"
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

            cohort_id = f"{specialization}{year}"
            instructor_id = f"I-{cohort_id}"

            data["cohorts"].append({
                "id": cohort_id,
                "year": year,
                "specialization": specialization
            })

            if year == 4:
                days = ["Sunday", "Monday"]
            else:
                days = ["Tuesday", "Wednesday"]

            data["instructors"].append({
                "id": instructor_id,
                "name": f"Dr. {cohort_id}",
                "availability": {
                    day: list(range(9))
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
                    "cohort_id": cohort_id
                })

                data["sessions"].append({
                    "id": f"{course_id}-T",
                    "course_id": course_id,
                    "instructor_id": instructor_id,
                    "session_type": "Theory",
                    "duration": 3
                })

                for g in range(1, 3):
                    data["sessions"].append({
                        "id": f"{course_id}-P{g}",
                        "course_id": course_id,
                        "instructor_id": instructor_id,
                        "session_type": "Practical",
                        "duration": 2,
                        "group_id": f"{cohort_id}-G{g}"
                    })

    return data


def get_impossible_data():
    data = get_sample_data()

    data["instructors"][0]["availability"] = {
        "Sunday": [0, 1, 2]
    }

    return data
