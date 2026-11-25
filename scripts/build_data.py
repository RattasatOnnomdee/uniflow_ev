"""Build the clean input tables for Uniflow EV from the raw data.

Outputs (data/clean/):
  schedule.csv     one row per class session: subject_id, course_id, day, start_time, end_time, building
  students.csv     one row per student: student_id, program, year, dorm, stop, mon ... fri (first subject_id of the day)
  points.csv       6 dorm stops + 9 class buildings + 1 depot (ศูนย์ประชุม, the EV rest point where every
                   route starts and ends) with lat/lon and x/y in metres
  distance_km.csv  straight-line distance between every pair of points (kept for comparison only)
  road_distance_km.csv, stop_mapping.csv  road-network km between the points' bus stops (scripts/road_network.py)

Run:  python3 scripts/build_data.py
"""
import glob
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

import road_network

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "clean"
SEED = 42
TERM = 1                      # only semester 1
DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
DAY_COLS = ["mon", "tue", "wed", "thu", "fri"]
BUILDINGS = ["LC1", "LC2", "LC3", "LC4", "LC5", "SC", "SC3", "LI", "EGR"]
FACULTY = "Faculty of Science and Technology"

# Where each class building is: an OpenStreetMap way/relation (centre of its outline),
# or a stop from stops.csv when the building is not in the map.
BUILDING_SOURCE = {
    "LC1": ("way", "141653618"),       # อาคารบรรยายเรียนรวม 1
    "LC2": ("way", "228535350"),       # อาคารบรรยายเรียนรวม 2
    "LC3": ("way", "228535374"),       # อาคารบรรยายเรียนรวม 3
    "LC4": ("way", "153124891"),       # อาคารบรรยายเรียนรวม 4
    "LC5": ("way", "153124911"),       # อาคารบรรยายเรียนรวม 5
    "SC": ("relation", "3058685"),     # อาคารเรียนรวม (Study Complex)
    "SC3": ("way", "574201560"),       # อาคารเรียนรวม 3
    "EGR": ("way", "233616809"),       # คณะวิศวกรรมศาสตร์
    "LI": ("stop", "Social"),          # not in the map: use the stop the team used for LI
}

# The bus stop a bus uses for each building (data/raw/stops.csv). The building position above stays for maps;
# driving uses the stop. LC2 and LC5 have no stop pin from the team: their stops are the nearest point of the
# drivable OpenStreetMap service road behind each building (verified=no in stops.csv, team choice 2026-11-24;
# before that they shared the LC3 / LC4 stops). The other stops are the team's pins on the building's side.
BUILDING_STOP = {
    "LC1": "Lecture", "LC2": "LC2", "LC3": "LC3", "LC4": "LC4", "LC5": "LC5",
    "SC": "SC1", "SC3": "SC2_SC3", "LI": "Social", "EGR": "Engineering",
}

# ---------------------------------------------------------------- schedules

ALIASES = {
    "case": ["case_key", "case_id", "รหัสกรณี"],
    "year": ["year", "ชั้นปี"],
    "term": ["term", "เทอม"],
    "day": ["day_name", "วัน"],
    "start": ["start_time", "เวลาเริ่ม"],
    "end": ["end_time", "เวลาจบ"],
    "building": ["building_id", "ตึก"],
    "course": ["course_id", "รหัสวิชา"],
    "kind": ["row_kind", "ชนิดรายการ", "mode"],
}
ONSITE = {"onsite", "meeting", "คาบเรียน", "เรียนที่ตึก"}


def to_minutes(t):
    """'09:30', '9:30:00' or datetime.time -> minutes after midnight (None if not a time)."""
    if pd.isna(t):
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})", str(t))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def load_csv_program(path):
    d = pd.read_csv(path, low_memory=False)
    col = {k: next(c for c in v if c in d.columns) for k, v in ALIASES.items()}
    d = d[list(col.values())].set_axis(list(col), axis=1)
    d["program"] = Path(path).stem.split("_รวม")[0]
    d["case"] = d["program"] + "::" + d["case"].astype(str)
    return d


def load_cs_program(path):
    """CS files keep cases (course + section list) and class times in separate sheets."""
    program = Path(path).stem.split("_รวม")[0]
    cases = pd.read_excel(path, sheet_name="กรณีตารางเรียน", header=5, dtype=str)
    times = pd.read_excel(path, sheet_name="คาบเรียน", header=5, dtype=str)
    if "มีวันเวลาจริง" in times:                       # special-program sheet also has display-only rows
        times = times[times["มีวันเวลาจริง"].str.lower() == "true"]
    times = times.rename(columns={"วัน/สถานะ": "วัน", "รูปแบบ": "รูปแบบเรียน"})

    rows = []
    for _, c in cases.iterrows():
        m = re.search(r"_Y(\d)S(\d)_", str(c["รหัสชุด"]))
        if not m:
            continue
        for k in range(1, 8):
            course, sec = c.get(f"วิชา {k}"), c.get(f"เซค {k}")
            if pd.notna(course) and pd.notna(sec):
                rows.append((c["รหัสชุด"], c["รหัสชุด"] + "::" + c["กรณี"], int(m.group(1)), int(m.group(2)), course, sec))
    picks = pd.DataFrame(rows, columns=["รหัสชุด", "case", "year", "term", "วิชา", "เซค"])
    d = picks.merge(times, on=["รหัสชุด", "วิชา", "เซค"])
    return pd.DataFrame({
        "case": program + "::" + d["case"], "year": d["year"], "term": d["term"],
        "day": d["วัน"], "start": d["เริ่ม"], "end": d["จบ"], "building": d["ตึก"],
        "course": d["วิชา"], "kind": d["รูปแบบเรียน"], "program": program,
    })


def load_all_schedules():
    files = [f for f in glob.glob(str(RAW / "*_*.csv")) if not Path(f).name.startswith("tu_")]
    parts = [load_csv_program(f) for f in sorted(files)]
    parts += [load_cs_program(f) for f in sorted(glob.glob(str(RAW / "CS_*.xlsx")))]
    d = pd.concat(parts, ignore_index=True)

    d["start"] = d["start"].map(to_minutes)
    d["end"] = d["end"].map(to_minutes)
    d["year"] = pd.to_numeric(d["year"], errors="coerce")
    d = d[(d["term"].astype(str) == str(TERM)) & d["kind"].isin(ONSITE) & d["day"].isin(DAYS)]
    d = d.dropna(subset=["year", "start", "end", "building", "course"])
    d = d.astype({"year": int, "start": int, "end": int})
    return d.drop_duplicates(["case", "day", "start", "end", "building", "course"])


# ---------------------------------------------------------------- students

def science_dorm_counts():
    x = pd.read_excel(RAW / "หอใน.xlsx", header=None)
    header = x.iloc[4].tolist()
    t = x.iloc[5:].set_axis(header, axis=1).set_index("Row Labels")
    row = t.loc[FACULTY].drop("Grand Total").dropna()
    return row.astype(int)


def build_students(first, rng):
    """first: one row per (case, day) with the subject_id of the first class."""
    dorm_counts = science_dorm_counts()
    dorms = np.repeat(dorm_counts.index.to_numpy(), dorm_counts.to_numpy())
    rng.shuffle(dorms)
    n = len(dorms)

    # equal number of students per program, then equal per year inside a program
    programs = sorted(first["program"].unique())
    prog = np.array([programs[i % len(programs)] for i in range(n)])
    rng.shuffle(prog)

    cases_by = first.groupby(["program", "year"])["case"].unique()
    wide = first.pivot(index="case", columns="day", values="subject_id").reindex(columns=DAYS)

    stop_of = pd.read_csv(ROOT / "data" / "stops" / "dorm_stop.csv").set_index("dorm")["home_stop"]
    rows, year_turn = [], {p: 0 for p in programs}
    for i in range(n):
        p = prog[i]
        years = sorted(y for (pp, y) in cases_by.index if pp == p)
        y = years[year_turn[p] % len(years)]
        year_turn[p] += 1
        case = rng.choice(cases_by[(p, y)])
        subj = wide.loc[case].tolist()
        rows.append([f"S{i + 1:04d}", p, y, dorms[i], stop_of[dorms[i]], *subj])
    return pd.DataFrame(rows, columns=["student_id", "program", "year", "dorm", "stop", *DAY_COLS])


# ---------------------------------------------------------------- points

def osm_centres():
    root = ET.parse(ROOT / "data" / "map" / "tu_rangsit_roads.osm").getroot()
    nodes = {n.get("id"): (float(n.get("lat")), float(n.get("lon"))) for n in root.iter("node")}
    ways = {w.get("id"): [nodes[n.get("ref")] for n in w.iter("nd") if n.get("ref") in nodes]
            for w in root.iter("way")}
    rels = {r.get("id"): [m.get("ref") for m in r.iter("member") if m.get("type") == "way"]
            for r in root.iter("relation")}

    def centre(pts):
        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)

    def get(kind, oid):
        if kind == "way":
            return centre(ways[oid])
        return centre([centre(ways[w]) for w in rels[oid] if ways.get(w)])
    return get


DEPOT = "Convention"          # stops.csv: "ศูนย์ประชุม / จุดพักรถ EV" (team decision 2026-11-23)


def build_points():
    stops = pd.read_csv(RAW / "stops.csv").set_index("id")
    dorm_stops = pd.read_csv(ROOT / "data" / "stops" / "dorm_stop.csv")["home_stop"].unique()
    get = osm_centres()

    rows = [(s, "dorm", stops.at[s, "name_th"], stops.at[s, "lat"], stops.at[s, "lon"], "stops.csv")
            for s in dorm_stops]
    for b in BUILDINGS:
        kind, oid = BUILDING_SOURCE[b]
        if kind == "stop":
            lat, lon, src = stops.at[oid, "lat"], stops.at[oid, "lon"], f"stops.csv:{oid}"
        else:
            (lat, lon), src = get(kind, oid), f"osm {kind}/{oid}"
        rows.append((b, "building", b, lat, lon, src))
    # depot: the EV rest point at the convention centre; every bus leaves from here and comes back here
    rows.append((DEPOT, "depot", stops.at[DEPOT, "name_th"], stops.at[DEPOT, "lat"], stops.at[DEPOT, "lon"],
                 "stops.csv"))
    p = pd.DataFrame(rows, columns=["point_id", "type", "name", "lat", "lon", "source"])
    # where the bus stops: dorm stops and the depot are stops already; buildings use BUILDING_STOP
    p["stop_id"] = [BUILDING_STOP.get(r.point_id, r.point_id) for r in p.itertuples()]
    p["stop_lat"] = p["stop_id"].map(stops["lat"])
    p["stop_lon"] = p["stop_id"].map(stops["lon"])

    # flat x/y in metres around the mean point, for drawing a 2D map
    lat0, lon0 = p["lat"].mean(), p["lon"].mean()
    p["x_m"] = ((p["lon"] - lon0) * 111_320 * math.cos(math.radians(lat0))).round(1)
    p["y_m"] = ((p["lat"] - lat0) * 110_574).round(1)
    return p


def haversine_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


# ---------------------------------------------------------------- main

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    d = load_all_schedules()

    # one subject_id per distinct session (same course at a different time/building = different id)
    sess = d[["course", "day", "start", "end", "building"]].drop_duplicates()
    sess = sess.sort_values(["course", "day", "start", "building"])
    sess["subject_id"] = sess["course"] + "-" + (sess.groupby("course").cumcount() + 1).astype(str)
    d = d.merge(sess, on=["course", "day", "start", "end", "building"])

    first = d.sort_values(["start", "building"]).drop_duplicates(["case", "day"])

    schedule = sess.rename(columns={"course": "course_id"})
    schedule["start_time"] = schedule["start"].map(hhmm)
    schedule["end_time"] = schedule["end"].map(hhmm)
    schedule = schedule[["subject_id", "course_id", "day", "start_time", "end_time", "building"]]
    schedule["day"] = pd.Categorical(schedule["day"], DAYS, ordered=True)
    schedule = schedule.sort_values(["subject_id"])
    schedule.to_csv(OUT / "schedule.csv", index=False)

    students = build_students(first, rng)
    students.to_csv(OUT / "students.csv", index=False)

    points = build_points()
    points.to_csv(OUT / "points.csv", index=False)
    ll = list(zip(points["lat"], points["lon"]))
    dist = pd.DataFrame([[round(haversine_km(a, b), 4) for b in ll] for a in ll],
                        index=points["point_id"], columns=points["point_id"])
    dist.to_csv(OUT / "distance_km.csv")
    # road-network km between the points' bus stops (scripts/road_network.py): what the model drives on
    road_network.build(points)

    # ---- report
    bld = schedule.set_index("subject_id")["building"]
    trips = students[DAY_COLS].stack().dropna()
    served = trips.map(bld).isin(BUILDINGS)
    print(f"sessions: {len(schedule)}   programs: {students['program'].nunique()}   students: {len(students)}")
    print(f"first-class trips (student x day): {len(trips)}   to the 9 buildings: {served.sum()}   elsewhere: {(~served).sum()}")
    print("elsewhere by building:", trips[~served].map(bld).value_counts().to_dict())
    print("students per program:", students["program"].value_counts().agg(["min", "max"]).to_dict())
    print("days with no class:", int(students[DAY_COLS].isna().sum().sum()))
    return schedule, students, points, dist


if __name__ == "__main__":
    main()
