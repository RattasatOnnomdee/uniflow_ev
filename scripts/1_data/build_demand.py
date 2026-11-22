"""Build the trips to the first class of each weekday: which student goes from which dorm point to
which building point, and by when.

Rules (assumptions for the report):
  - Every student goes to the first class of each weekday their (program, year) has classes.
  - If the first time slot has several parallel courses (electives / sections), the group's students
    are split over them evenly (round-robin by student id).
  - Dorm building -> dorm point and class building -> building point from data/config/places.csv.
  - Walk rule: if the straight-line distance from the dorm point to the building point is at most
    WALK_KM, the student walks and is not a bus rider.
  - On time = reach the building point at least MARGIN_MIN minutes before the class starts.

Input : data/clean/students.csv, data/clean/class_sessions.csv, data/config/places.csv,
        data/derived/distance_km.csv
Output: data/clean/demand.csv  -> one row per student x day (first class), mode bus / walk

Run: python3 scripts/1_data/build_demand.py   (after scripts/1_data/build_map.py)
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CLEAN = ROOT / "data" / "clean"
WALK_KM = 0.5        # walk instead of taking the bus at or below this distance
MARGIN_MIN = 10      # must arrive this many minutes before class starts
WEEKDAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]


def to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def main():
    students = pd.read_csv(CLEAN / "students.csv", encoding="utf-8-sig", dtype=str)
    students = students[students["has_timetable"] == "True"]
    sessions = pd.read_csv(CLEAN / "class_sessions.csv", encoding="utf-8-sig", dtype=str)
    places = pd.read_csv(ROOT / "data" / "config" / "places.csv", dtype=str)
    D = pd.read_csv(ROOT / "data" / "derived" / "distance_km.csv", index_col=0, encoding="utf-8-sig")

    member = {m: p for p, ms in zip(places["place"], places["members"]) for m in ms.split("|")}
    for col, what in ((students["dorm"], "dorm"), (sessions["building"], "building")):
        missing = set(col) - set(member)
        assert not missing, f"no point for {what} {missing}: add them to data/config/places.csv"

    # first time slot of each (program, year, day); keep every parallel course in that slot
    keys = ["program", "year", "day"]
    sessions["first"] = sessions.groupby(keys)["start_time"].transform("min")
    first = (sessions[sessions["start_time"] == sessions["first"]]
             .drop_duplicates(keys + ["course_id", "building"])
             .sort_values(keys + ["course_id", "building"]))
    first["option"] = first.groupby(keys).cumcount()
    first["n_options"] = first.groupby(keys)["option"].transform("size")

    students = students.sort_values("student_id").copy()
    students["rank"] = students.groupby(["program", "year"]).cumcount()
    days = first[keys + ["n_options"]].drop_duplicates()
    d = students.merge(days, on=["program", "year"])
    d["option"] = d["rank"] % d["n_options"]
    d = d.merge(first[keys + ["option", "course_id", "start_time", "building"]], on=keys + ["option"])

    d["home"] = d["dorm"].map(member)
    d["dest"] = d["building"].map(member)
    d["dist_km"] = [D.at[h, b] for h, b in zip(d["home"], d["dest"])]
    d["mode"] = (d["dist_km"] <= WALK_KM).map({True: "walk", False: "bus"})
    d["deadline_min"] = d["start_time"].map(to_min) - MARGIN_MIN
    d["day"] = pd.Categorical(d["day"], WEEKDAYS, ordered=True)
    cols = ["student_id", "program", "year", "dorm", "home", "day", "course_id", "start_time",
            "building", "dest", "dist_km", "mode", "deadline_min"]
    d = d.sort_values(["day", "start_time", "student_id"])[cols]
    d.to_csv(CLEAN / "demand.csv", index=False, encoding="utf-8-sig")

    bus = d[d["mode"] == "bus"]
    print(f"demand.csv: {len(d)} student-days ({d['student_id'].nunique()} students), "
          f"bus {len(bus)}, walk {len(d) - len(bus)}")
    print("\nbus riders, dorm point -> building point (all 5 days):")
    print(bus.pivot_table(index="home", columns="dest", values="student_id", aggfunc="count", fill_value=0).to_string())
    print("\nbus riders by first-class start time x day:")
    print(bus.pivot_table(index="start_time", columns="day", values="student_id", aggfunc="count",
                          fill_value=0, observed=True).to_string())


if __name__ == "__main__":
    main()
