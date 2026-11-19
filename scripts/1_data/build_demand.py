"""Build the first-class-of-the-day trips: who goes from which stop to which stop, by when.

Rules (write these in the report as assumptions):
  - Students of programs with no timetable yet (has_timetable = False) are skipped.
  - Every student goes to the first class of each weekday their (program, year) has classes.
  - When the first time slot has several parallel courses (electives / sections), the group's
    students are split over them evenly (round-robin by student id).
  - Class building -> alighting stop from data/config/building_stop.csv; the student may get off
    at the main stop or any alternative stop of that building.
  - Walk rule: if the road distance from the student's stop (home or the stop across the road)
    to any stop of the class building is <= WALK_KM, the student walks and is not bus demand.
  - A student is on time if they reach the class building by start_time - MARGIN_MIN.

Input : data/clean/students.csv, data/clean/class_sessions.csv,
        data/config/building_stop.csv, data/derived/osm_distance_km.json
Output: data/clean/demand.csv     -> one row per student x day (first class)
        data/clean/demand_od.csv  -> bus riders per day x start time x home stop x class stop

Run: python3 scripts/1_data/build_demand.py   (after scripts/1_data/assign_dorms.py)
"""
from pathlib import Path
import json
import warnings

import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[2]
CLEAN = ROOT / "data" / "clean"
WALK_KM = 0.5        # walk instead of taking the bus at or below this distance
MARGIN_MIN = 5       # must arrive this many minutes before class starts
WALK_KMH = 4.5       # walking speed, used for walk time
WEEKDAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]


def minus_minutes(hhmm: pd.Series, m: int) -> pd.Series:
    t = pd.to_datetime(hhmm, format="%H:%M") - pd.Timedelta(minutes=m)
    return t.dt.strftime("%H:%M")


def main():
    students = pd.read_csv(CLEAN / "students.csv", encoding="utf-8-sig", dtype=str)
    pending = students["has_timetable"] != "True"
    print(f"skip {pending.sum()} students of programs with no timetable yet")
    students = students[~pending].drop(columns="has_timetable")
    sessions = pd.read_csv(CLEAN / "class_sessions.csv", encoding="utf-8-sig", dtype=str)
    bstop = pd.read_csv(ROOT / "data" / "config" / "building_stop.csv", dtype=str).fillna("")
    dist = json.load(open(ROOT / "data" / "derived" / "osm_distance_km.json"))

    missing = set(sessions["building"]) - set(bstop["building"])
    assert not missing, f"no stop for class buildings {missing}: add them to data/config/building_stop.csv"

    # first time slot of each (program, year, day); keep every parallel course in that slot
    keys = ["program", "year", "day"]
    sessions["first"] = sessions.groupby(keys)["start_time"].transform("min")
    first = (sessions[sessions["start_time"] == sessions["first"]]
             .drop_duplicates(keys + ["course_id", "building"])
             .sort_values(keys + ["course_id", "building"]))
    first["option"] = first.groupby(keys).cumcount()
    first["n_options"] = first.groupby(keys)["option"].transform("size")

    # every student x every day their group has class; pick one parallel course round-robin
    students["rank"] = students.sort_values("student_id").groupby(["program", "year"]).cumcount()
    days = first[keys + ["n_options"]].drop_duplicates()
    d = students.merge(days, on=["program", "year"])
    d["option"] = d["rank"] % d["n_options"]
    d = d.merge(first[keys + ["option", "course_id", "start_time", "end_time", "building"]],
                on=keys + ["option"])
    d = d.merge(bstop[["building", "dest_stop", "dest_alt_stops"]], on="building")

    # walk rule: shortest distance from either side of the home stop to any stop of the building
    def walk_km(r):
        origins = [s for s in (r["home_stop"], r["alt_stop"]) if isinstance(s, str) and s]
        dests = [r["dest_stop"]] + [s for s in r["dest_alt_stops"].split("|") if s]
        return min(dist[o][x] for o in origins for x in dests)

    d["walk_km"] = d.apply(walk_km, axis=1).round(3)
    d["mode"] = (d["walk_km"] <= WALK_KM).map({True: "walk", False: "bus"})
    d["walk_min"] = (d["walk_km"] / WALK_KMH * 60).round(1).where(d["mode"] == "walk")
    d["latest_arrival"] = minus_minutes(d["start_time"], MARGIN_MIN)

    d["day"] = pd.Categorical(d["day"], WEEKDAYS, ordered=True)
    cols = ["student_id", "program", "year", "dorm", "day", "course_id", "start_time", "end_time",
            "building", "home_stop", "alt_stop", "dest_stop", "dest_alt_stops", "walk_km", "mode",
            "walk_min", "latest_arrival"]
    d = d.sort_values(["day", "start_time", "student_id"])[cols]
    d.to_csv(CLEAN / "demand.csv", index=False, encoding="utf-8-sig")

    bus = d[d["mode"] == "bus"]
    od = (bus.groupby(["day", "start_time", "latest_arrival", "home_stop", "dest_stop"], observed=True)
             .size().reset_index(name="riders"))
    od.to_csv(CLEAN / "demand_od.csv", index=False, encoding="utf-8-sig")

    print(f"demand.csv: {len(d)} student-days ({d['student_id'].nunique()} students), "
          f"bus {len(bus)}, walk {(d['mode'] == 'walk').sum()}")
    print("\nbus riders by day x first-class start time:")
    print(bus.pivot_table(index="start_time", columns="day", values="student_id",
                          aggfunc="count", fill_value=0, observed=True).to_string())
    print("\nbus riders by home stop -> class stop (all days):")
    print(bus.pivot_table(index="home_stop", columns="dest_stop", values="student_id",
                          aggfunc="count", fill_value=0).to_string())
    print("\nwalkers by home stop -> building:")
    print(d[d["mode"] == "walk"].groupby(["home_stop", "building"]).size().to_string())
    print(f"\ndemand_od.csv: {len(od)} rows, peak group {od['riders'].max()} riders")


if __name__ == "__main__":
    main()
