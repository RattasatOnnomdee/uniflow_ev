# Builds notebooks/uniflow_ev.ipynb (code cells pull the code from scripts/ with src()). Run: python3 notebooks/make_notebook.py
import nbformat as nbf
from nbformat.v4 import new_markdown_cell as md, new_code_cell as code

C = []
def M(s): C.append(md(s.strip("\n")))
def K(s): C.append(code(s.strip("\n")))

M("""
# Uniflow EV: ลำดับการทำงานทั้งหมด (พร้อมโค้ด)

notebook นี้มีโค้ดของทุกขั้นตอนอยู่ในตัว รันจากบนลงล่างจะได้ผลเหมือนสคริปต์ทุกอย่าง
แต่ละขั้นจะพิมพ์ `▶ ขั้นที่ …` บอกว่ากำลังทำอะไรอยู่

- โค้ดชุดเดียวกันเก็บไว้ใน `scripts/build_data.py` (ขั้นที่ 1–5), `scripts/old_timetable.py` (ขั้นที่ 7–8) และ `scripts/model.py`, `solution.py`, `simulate.py`, `test_simulate.py` (ขั้นที่ 10), `moves.py`, `algorithms.py` (ขั้นที่ 11), `stats.py`, `timetable.py`, `run_experiment.py`, `export_timetable.py` (ขั้นที่ 13) สำหรับรันจาก terminal
  **ถ้าแก้โค้ดที่ใดที่หนึ่ง ต้องแก้อีกที่ให้ตรงกันด้วย**
- นิยามปัญหาและที่มาของแต่ละส่วนอยู่ใน `docs/problem_definition.md`

| ขั้น | ทำอะไร | ผลลัพธ์ |
|---|---|---|
| 0 | ตั้งค่า: path และค่าคงที่ | — |
| 1 | อ่านตารางเรียนทุกสาขา แล้วรวมเป็นตารางเดียว | ตารางคาบเรียนดิบ |
| 2 | ให้แต่ละคาบมี subject_id และหาคาบแรกของแต่ละวัน | `data/clean/schedule.csv` |
| 3 | สร้างนักศึกษา 1,124 คน | `data/clean/students.csv` |
| 4 | สร้าง 16 จุด (รวมจุดพักรถศูนย์ประชุม) และตารางระยะทาง | `data/clean/points.csv`, `distance_km.csv` |
| 5 | ตรวจผล และดูความต้องการเดินทาง | N, B_min |
| 6 | วาดแผนที่ 16 จุด | กราฟ |
| 7 | นับรอบรถของตารางเก่า | B_old |
| 8 | จำลองคนสายของตารางเก่า | สัดส่วนคนสาย |
| 9 | คำนวณ Z ของตารางเก่า | Z_old |
| 10 | ระบบใหม่: ค่าคงที่, รูปแบบ solution, ตัวจำลอง, ทดสอบ, สุ่ม 1,000 ชุด | Z ของ random baseline |
| 11 | อัลกอริทึม RS, SA, GA, PSO, ACO และลองรันสั้น ๆ | ทุกตัวทำงานได้ |
| 12 | trade-off ของน้ำหนัก λ (โมเดลก่อนเพิ่มจุดพักรถ) | เหตุผลที่เลือก λ1 = 0.7 |
| **13** | **แบบ D (ผลหลัก): routing อย่างเดียว ตารางล็อกทุก 10 นาที Z = คนสาย + ระยะทาง**: ผล, สถิติ, ตารางเดินรถ, แผนที่, เทียบทุกแบบ, โค้ดที่รันจาก terminal | **ผลหลัก** |
""")

M("""
## ขั้นที่ 0: ตั้งค่า

กำหนดตำแหน่งโฟลเดอร์และค่าคงที่ทั้งหมดของโปรเจกต์ไว้ที่เดียว
""")
K('''
import glob, json, math, re, warnings
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")
pd.set_option("display.max_columns", 20)

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "clean"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 42                     # random seed for building students
TERM = 1                      # only semester 1
DAYS_TH = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
DAY_COLS = ["mon", "tue", "wed", "thu", "fri"]
BUILDINGS = ["LC1", "LC2", "LC3", "LC4", "LC5", "SC", "SC3", "LI", "EGR"]
FACULTY = "Faculty of Science and Technology"

CAP = 35                      # seats per bus
SPEED = 30.0                  # km/h
DWELL_S = (15, 20)            # seconds stopped at each stop
W0, W1 = 7 * 60 + 30, 18 * 60 # service window 07:30-18:00 (minutes after midnight)

print("▶ ขั้นที่ 0: ตั้งค่าเสร็จ  project =", ROOT)
''')

M("""
## ขั้นที่ 1: อ่านตารางเรียนทุกสาขา

ไฟล์ตารางเรียนของแต่ละสาขาตั้งชื่อคอลัมน์ไม่เหมือนกัน จึงต้องจัดให้เป็นรูปแบบเดียวกันก่อน

- **CSV ส่วนใหญ่:** ใช้ชื่อคอลัมน์อังกฤษ เช่น `case_id`, `day_name`, `start_time`, `building_id`
- **เคมีและอาหาร:** ใช้ชื่อคอลัมน์ไทย เช่น `รหัสกรณี`, `วัน`, `เวลาเริ่ม`, `ตึก`
- **CS (xlsx):** แยกเก็บ 2 ชีต ชีตหนึ่งบอกว่าแต่ละกรณีลงวิชาและเซคอะไร อีกชีตบอกเวลาและตึกของแต่ละเซค จึงต้อง join กันก่อน

**กรณี (case)** คือตารางเรียน 1 แบบที่นักศึกษาสาขาและชั้นปีนั้นอาจลงได้ ซึ่งต่างกันตามเซคที่เลือก

### 1.1 ชื่อคอลัมน์ที่ใช้แทนกันได้ และฟังก์ชันแปลงเวลา
""")
K('''
# column name in our table : possible names in the raw files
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
ONSITE = {"onsite", "meeting", "คาบเรียน", "เรียนที่ตึก"}   # rows that are real classes in a building


def to_minutes(t):
    """'09:30', '9:30:00' or datetime.time -> minutes after midnight (None if not a time)."""
    if pd.isna(t):
        return None
    m = re.match(r"^(\\d{1,2}):(\\d{2})", str(t))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


print(to_minutes("09:30"), hhmm(570))
''')
M("### 1.2 อ่านไฟล์ CSV หนึ่งไฟล์")
K('''
def load_csv_program(path):
    d = pd.read_csv(path, low_memory=False)
    col = {k: next(c for c in v if c in d.columns) for k, v in ALIASES.items()}
    d = d[list(col.values())].set_axis(list(col), axis=1)
    d["program"] = Path(path).stem.split("_รวม")[0]
    d["case"] = d["program"] + "::" + d["case"].astype(str)
    return d
''')
M("### 1.3 อ่านไฟล์ CS (xlsx) หนึ่งไฟล์\n\njoin ชีต `กรณีตารางเรียน` (วิชาและเซคของแต่ละกรณี) กับชีต `คาบเรียน` (วัน เวลา ตึกของแต่ละเซค)")
K('''
def load_cs_program(path):
    program = Path(path).stem.split("_รวม")[0]
    cases = pd.read_excel(path, sheet_name="กรณีตารางเรียน", header=5, dtype=str)
    times = pd.read_excel(path, sheet_name="คาบเรียน", header=5, dtype=str)
    if "มีวันเวลาจริง" in times:                       # special-program sheet also has display-only rows
        times = times[times["มีวันเวลาจริง"].str.lower() == "true"]
    times = times.rename(columns={"วัน/สถานะ": "วัน", "รูปแบบ": "รูปแบบเรียน"})

    rows = []
    for _, c in cases.iterrows():
        m = re.search(r"_Y(\\d)S(\\d)_", str(c["รหัสชุด"]))      # year and term are in the set id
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
''')
M("""
### 1.4 อ่านทุกไฟล์แล้วกรองให้เหลือเฉพาะที่ใช้

เก็บเฉพาะ: เทอม 1, คาบที่เรียนที่ตึก (ไม่ใช่ออนไลน์หรือโครงงาน), วันจันทร์–ศุกร์ และแถวที่มีเวลาและตึกครบ
""")
K('''
print("▶ ขั้นที่ 1: อ่านตารางเรียนทุกสาขา ...")
csv_files = sorted(f for f in glob.glob(str(RAW / "*_*.csv")) if not Path(f).name.startswith("tu_"))
xlsx_files = sorted(glob.glob(str(RAW / "CS_*.xlsx")))
parts = []
for f in csv_files:
    parts.append(load_csv_program(f)); print("   อ่านแล้ว", Path(f).name)
for f in xlsx_files:
    parts.append(load_cs_program(f)); print("   อ่านแล้ว", Path(f).name)
d = pd.concat(parts, ignore_index=True)
print(f"   รวมทุกไฟล์: {len(d):,} แถว")

d["start"] = d["start"].map(to_minutes)
d["end"] = d["end"].map(to_minutes)
d["year"] = pd.to_numeric(d["year"], errors="coerce")
d = d[(d["term"].astype(str) == str(TERM)) & d["kind"].isin(ONSITE) & d["day"].isin(DAYS_TH)]
d = d.dropna(subset=["year", "start", "end", "building", "course"])
d = d.astype({"year": int, "start": int, "end": int})
d = d.drop_duplicates(["case", "day", "start", "end", "building", "course"])
print(f"   หลังกรอง: {len(d):,} แถว, {d['program'].nunique()} สาขา, {d['case'].nunique():,} กรณีตารางเรียน")
d.head()
''')

M("""
## ขั้นที่ 2: subject_id และคาบแรกของแต่ละวัน

**ปัญหาที่อาจารย์ทัก:** วิชาเดียวกันมีหลายเซค และเรียนคนละวัน คนละเวลา หรือคนละตึก
ถ้าใช้แค่รหัสวิชาเป็น key จะ join ผิด

**วิธีแก้:** ให้แต่ละคาบ (วิชา + วัน + เวลา + ตึก) มีรหัสของตัวเอง เช่น `SC128-1`, `SC128-2`

จากนั้นหาคาบแรกของแต่ละกรณีในแต่ละวัน คือคาบที่เริ่มเร็วที่สุด
""")
K('''
print("▶ ขั้นที่ 2: สร้าง subject_id และหาคาบแรก ...")
sess = d[["course", "day", "start", "end", "building"]].drop_duplicates()
sess = sess.sort_values(["course", "day", "start", "building"])
sess["subject_id"] = sess["course"] + "-" + (sess.groupby("course").cumcount() + 1).astype(str)
d = d.merge(sess, on=["course", "day", "start", "end", "building"])

# first class of each case on each day = earliest start
first = d.sort_values(["start", "building"]).drop_duplicates(["case", "day"])

schedule = sess.rename(columns={"course": "course_id"})
schedule["start_time"] = schedule["start"].map(hhmm)
schedule["end_time"] = schedule["end"].map(hhmm)
schedule = schedule[["subject_id", "course_id", "day", "start_time", "end_time", "building"]]
schedule["day"] = pd.Categorical(schedule["day"], DAYS_TH, ordered=True)
schedule = schedule.sort_values(["subject_id"])
schedule.to_csv(OUT / "schedule.csv", index=False)
print(f"   {len(schedule)} คาบ -> data/clean/schedule.csv")
schedule.head(8)
''')

M("""
## ขั้นที่ 3: สร้างนักศึกษา 1,124 คน

ข้อมูลจริงมีแค่จำนวนคนคณะวิทย์ในแต่ละตึกหอ ไม่มีรายชื่อว่าใครเรียนสาขาไหน จึงสร้างนักศึกษาขึ้นตามกติกานี้ (seed = 42)

1. **หอ:** ใช้จำนวนคนจริงของแต่ละตึกหอจาก `หอใน.xlsx` แล้วสุ่มลำดับ
2. **สาขา:** แบ่งเท่ากันทุกสาขา
3. **ชั้นปี:** วนแบ่งเท่ากันในแต่ละสาขา
4. **ตารางเรียน:** สุ่ม 1 กรณีของสาขาและชั้นปีนั้น แล้วเก็บ subject_id ของคาบแรกแต่ละวันไว้ในคอลัมน์ mon–fri
5. **ป้ายขึ้นรถ:** ดูจาก `data/config/dorm_stop.csv`

### 3.1 จำนวนคนคณะวิทย์ในแต่ละตึกหอ
""")
K('''
def science_dorm_counts():
    x = pd.read_excel(RAW / "หอใน.xlsx", header=None)
    header = x.iloc[4].tolist()                      # row 5 of the sheet holds the dorm names
    t = x.iloc[5:].set_axis(header, axis=1).set_index("Row Labels")
    row = t.loc[FACULTY].drop("Grand Total").dropna()
    return row.astype(int)


dorm_counts = science_dorm_counts()
print("รวม", dorm_counts.sum(), "คน")
dorm_counts.to_frame("students").T
''')
M("### 3.2 สร้างนักศึกษา")
K('''
def build_students(first, rng):
    dorm_counts = science_dorm_counts()
    dorms = np.repeat(dorm_counts.index.to_numpy(), dorm_counts.to_numpy())   # one entry per real student
    rng.shuffle(dorms)
    n = len(dorms)

    # equal number of students per program
    programs = sorted(first["program"].unique())
    prog = np.array([programs[i % len(programs)] for i in range(n)])
    rng.shuffle(prog)

    cases_by = first.groupby(["program", "year"])["case"].unique()
    wide = first.pivot(index="case", columns="day", values="subject_id").reindex(columns=DAYS_TH)

    stop_of = pd.read_csv(ROOT / "data" / "config" / "dorm_stop.csv").set_index("dorm")["home_stop"]
    rows, year_turn = [], {p: 0 for p in programs}
    for i in range(n):
        p = prog[i]
        years = sorted(y for (pp, y) in cases_by.index if pp == p)
        y = years[year_turn[p] % len(years)]           # equal per year inside a program
        year_turn[p] += 1
        case = rng.choice(cases_by[(p, y)])            # one random timetable of that program and year
        subj = wide.loc[case].tolist()
        rows.append([f"S{i + 1:04d}", p, y, dorms[i], stop_of[dorms[i]], *subj])
    return pd.DataFrame(rows, columns=["student_id", "program", "year", "dorm", "stop", *DAY_COLS])


print("▶ ขั้นที่ 3: สร้างนักศึกษา ...")
rng = np.random.default_rng(SEED)
students = build_students(first, rng)
students.to_csv(OUT / "students.csv", index=False)
print(f"   {len(students)} คน -> data/clean/students.csv")
students.head(8)
''')
K("students.groupby('program').size().rename('students').to_frame().T")

M("""
## ขั้นที่ 4: 16 จุด และตารางระยะทาง

- **ป้ายหอ 6 ป้าย:** พิกัดจาก `stops.csv` (ทีมปักเอง)
- **จุดพักรถ 1 จุด:** ศูนย์ประชุม (`Convention` ใน `stops.csv`) รถทุกคันออกจากที่นี่และกลับมาจอดที่นี่ (C9, ทีมกำหนด)
- **ตึกเรียน 9 ตึก:** ใช้จุดกึ่งกลางของรูปตึกในแผนที่ OpenStreetMap ยกเว้น LI ที่ไม่มีในแผนที่ จึงใช้พิกัดป้าย Social แทน
- **ระยะทาง:** ระยะเส้นตรงบนผิวโลก (haversine)
- **x/y (เมตร):** แปลงจาก lat/lon ไว้วาดแผนที่ 2 มิติ

### 4.1 ตึกแต่ละตึกอยู่ตรงไหนในแผนที่
""")
K('''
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


def osm_centres():
    """Return a function (kind, osm id) -> centre (lat, lon) of that building outline."""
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
''')
M("### 4.2 สร้างตารางจุด และตารางระยะทาง")
K('''
DEPOT = "Convention"          # stops.csv: "ศูนย์ประชุม / จุดพักรถ EV" (team decision 2026-11-23)


def build_points():
    stops = pd.read_csv(RAW / "stops.csv").set_index("id")
    dorm_stops = pd.read_csv(ROOT / "data" / "config" / "dorm_stop.csv")["home_stop"].unique()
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

    # flat x/y in metres around the mean point, for drawing a 2D map
    lat0, lon0 = p["lat"].mean(), p["lon"].mean()
    p["x_m"] = ((p["lon"] - lon0) * 111_320 * math.cos(math.radians(lat0))).round(1)
    p["y_m"] = ((p["lat"] - lat0) * 110_574).round(1)
    return p


def haversine_km(a, b):
    """Straight-line distance in km between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


print("▶ ขั้นที่ 4: สร้าง 16 จุดและตารางระยะทาง ...")
points = build_points()
points.to_csv(OUT / "points.csv", index=False)
ll = list(zip(points["lat"], points["lon"]))
dist = pd.DataFrame([[round(haversine_km(a, b), 4) for b in ll] for a in ll],
                    index=points["point_id"], columns=points["point_id"])
dist.to_csv(OUT / "distance_km.csv")
print(f"   {len(points)} จุด -> data/clean/points.csv, distance_km.csv")
points
''')
M("ตารางระยะทาง (กม.):")
K("dist.round(2)")
M("เวลาวิ่งระหว่างจุดที่ 30 กม./ชม. (นาที) = ระยะ ÷ 30 × 60:")
K("(dist / SPEED * 60).round(1)")

M("""
## ขั้นที่ 5: ตรวจผล และดูความต้องการเดินทาง

แปลงนักศึกษาเป็นการเดินทางไปคาบแรก 1 แถวต่อ (นักศึกษา × วัน) แล้วหาค่าคงที่ที่ใช้ใน objective

- **N** = จำนวนครั้งที่มีคาบแรก รวม 5 วัน
- **B_min** = ⌈จำนวนคนในวันที่มากที่สุด ÷ 35⌉ คือรอบรถน้อยที่สุดที่เป็นไปได้ทางทฤษฎี

คาบแรกที่อยู่นอก 9 ตึก เช่น ปิยชาติ จะไม่นับ
""")
K('''
print("▶ ขั้นที่ 5: ดูความต้องการเดินทาง ...")
info = schedule.set_index("subject_id")
trips = students.melt(id_vars=["student_id", "stop"], value_vars=DAY_COLS,
                      var_name="day", value_name="subject_id").dropna()
trips["building"] = trips["subject_id"].map(info["building"])
trips["start"] = trips["subject_id"].map(info["start_time"])
outside = trips[~trips["building"].isin(BUILDINGS)]
trips = trips[trips["building"].isin(BUILDINGS)]
print("   คาบแรกนอก 9 ตึก (ไม่นับ):", outside["building"].value_counts().to_dict())

N = len(trips)
per_day = trips.groupby("day").size().reindex(DAY_COLS)
B_min = math.ceil(per_day.max() / CAP)
print(f"   N = {N}")
print("   ต่อวัน:", per_day.to_dict())
print(f"   B_min = ceil({per_day.max()} / {CAP}) = {B_min}")
''')
K('''
fig, ax = plt.subplots(1, 3, figsize=(15, 3.5))
trips["start"].value_counts().sort_index().plot.bar(ax=ax[0], title="first class start time")
trips["building"].value_counts().plot.bar(ax=ax[1], title="class building")
trips["stop"].value_counts().plot.bar(ax=ax[2], title="dorm stop")
plt.tight_layout()
''')

M("""
## ขั้นที่ 6: แผนที่ 16 จุดแบบกราฟ

วาดเป็นกราฟ: วงกลม = จุด, เส้น = ระยะเส้นตรงระหว่างจุด (เมตร)

- วงกลมสีฟ้า = ป้ายหอ
- วงกลมสีส้ม = ตึกเรียน
- สี่เหลี่ยมสีเทา = จุดพักรถศูนย์ประชุม

ในแบบจำลอง รถวิ่งจากจุดใดไปจุดใดก็ได้ (ทุกคู่เชื่อมกัน 120 เส้น) ถ้าวาดครบทุกเส้น ภาพจะอ่านไม่ออก
จึงวาดเฉพาะเส้นระหว่าง "จุดเพื่อนบ้าน" ด้วยวิธี Delaunay triangulation ซึ่งเชื่อมทุกจุดเข้าด้วยกันโดยไม่มีเส้นตัดกัน
ระยะของทุกคู่ดูได้จากตารางระยะทางในขั้นที่ 4
""")
K('''
from scipy.spatial import Delaunay

print("▶ ขั้นที่ 6: วาดแผนที่ ...")
xy = points.set_index("point_id")[["x_m", "y_m"]]
kind = points.set_index("point_id")["type"]

ids = list(xy.index)
edges = set()                                    # neighbour pairs from Delaunay triangles
for tri in Delaunay(xy.to_numpy()).simplices:
    for i in range(3):
        a, b = ids[tri[i]], ids[tri[(i + 1) % 3]]
        edges.add(tuple(sorted((a, b))))

fig, ax = plt.subplots(figsize=(13, 10))
for a, b in sorted(edges):
    (x1, y1), (x2, y2) = xy.loc[a], xy.loc[b]
    ax.plot([x1, x2], [y1, y2], color="black", lw=1.2, zorder=1)
    ax.text((x1 + x2) / 2, (y1 + y2) / 2, f"{dist.at[a, b] * 1000:.0f} m", fontsize=8, ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9), zorder=2)
for p, (x, y) in xy.iterrows():
    face = {"dorm": "#cfe3ff", "building": "#ffd9b0", "depot": "#d0d0d0"}[kind[p]]
    ax.scatter(x, y, s=260, c=face, marker="s" if kind[p] == "depot" else "o", edgecolors="black", linewidths=1.2,
               zorder=3)
    ax.annotate(p, (x, y), xytext=(9, 9), textcoords="offset points", fontsize=10, weight="bold", zorder=4,
                bbox=dict(boxstyle="round,pad=0.15", fc=face, ec="none", alpha=0.9))
ax.set_aspect("equal"); ax.margins(0.08); ax.axis("off")
ax.set_title("16 points: neighbouring pairs (Delaunay), straight-line distance")
print(f"   วาด {len(edges)} เส้น จากทั้งหมด {len(xy) * (len(xy) - 1) // 2} คู่")
''')

M("""
## ขั้นที่ 7: นับรอบรถของตารางเก่า (B_old)

**ที่มาของข้อมูล:** ป้ายสายรถทางการใน `docs/reference/route_cards/` ซึ่งทีมพิมพ์ลงใน `data/raw/routes.json`

**วิธีนับ** (ใช้แค่เวลาเริ่มกับความถี่ ไม่ใช้ระยะหรือความเร็ว):

1. ความถี่ใช้ค่ากลางของช่วงบนป้าย เช่น 15–20 นาที ใช้ 17.5 นาที
2. ไล่เวลาออกรถจากเวลาเริ่ม: เริ่ม, เริ่ม + h, เริ่ม + 2h, …
3. นับเฉพาะรอบที่ออกในช่วง 07:30–17:59
""")
K('''
ROUTES = json.load(open(RAW / "routes.json"))


def tmin(s):
    """'07:30' -> 450"""
    return int(s[:2]) * 60 + int(s[3:5])


def hhmm_half(m):
    """minutes (may be x.5) -> '07:42.5'"""
    m = round(m * 2) / 2
    return f"{int(m // 60):02d}:{int(m % 60):02d}" + (".5" if m % 1 else "")


def departures(start, end, hw):
    """start, start + hw, start + 2hw, ... up to end"""
    out, t = [], start
    while t <= end:
        out.append(t)
        t += hw
    return out


print("▶ ขั้นที่ 7: นับรอบรถของตารางเก่า ...")
rows = []
for r in ROUTES["routes"]:
    lo, hi = r["headway_min"]
    hw = (lo + hi) / 2
    deps = [t for t in departures(tmin(r["start"]), tmin(r["end"]), hw) if W0 <= t < W1]
    rows.append(dict(route=r["name"], service=f'{r["start"]}-{r["end"]}', printed=f"{lo}-{hi}",
                     headway_used=hw, first=hhmm_half(deps[0]), last=hhmm_half(deps[-1]), rounds=len(deps)))
old_rounds = pd.DataFrame(rows)
B_old = int(old_rounds["rounds"].sum())
print(f"   B_old = {B_old}")
old_rounds
''')

M("""
## ขั้นที่ 8: จำลองคนสายของตารางเก่า

ใช้กฎเดียวกับระบบใหม่: ระยะเส้นตรง 30 กม./ชม. จอดป้ายละ 15–20 วินาที รถจุ 35 คน และเลือกรอบที่ถึงตึก 5–10 นาทีก่อนเรียน (ถ้าไม่มีใช้รอบสำรอง)

ข้อตกลงเพิ่มเติมสำหรับระบบเก่า:
- ส่งรถ 1 คันต่อรอบ
- ความถี่สุ่มในช่วงบนป้าย
- ป้ายเก่าไม่ได้อยู่ที่ตึก นักศึกษาจึงเดิน (5 กม./ชม.) ไปป้ายที่อยู่ในรัศมี 500 ม.

### 8.1 แปลงสายรถเก่าเป็นลำดับป้าย พร้อมระยะสะสม

สายที่ "วนกลับเส้นทางเดิม" จะวิ่ง START → END แล้วย้อนกลับมาทางเดิม
""")
K('''
WALK, WALK_MAX_KM = 5.0, 0.5


def build_routes():
    stops = pd.read_csv(RAW / "stops.csv").set_index("id")
    coord = {i: (r.lat, r.lon) for i, r in stops.iterrows()}
    groups = ROUTES["groups"]

    def resolve(e):
        if isinstance(e, dict):                      # a "via" point: a stop id or a road point
            v = e["via"]
            return (v, coord[v]) if isinstance(v, str) else (None, tuple(v))
        sid = groups[e][0] if e in groups else e     # printed name -> stop id
        return sid, coord[sid]

    out = []
    for r in ROUTES["routes"]:
        seq = [resolve(e) for e in r["stops"]]
        if r.get("return_same_way"):                 # START -> END, then back the same way
            back = [resolve(e) for e in r["stops"]
                    if not (isinstance(e, dict) and e.get("outbound_only"))][::-1][1:]
            back = back[:-1] + [resolve(e) for e in r.get("return_via_end", [])] + back[-1:]
            seq = seq + back
        km = [0.0]
        for a, b in zip(seq, seq[1:]):
            km.append(km[-1] + haversine_km(a[1], b[1]))
        pos, n = [], 0                               # (stop id, km from start, stops before it)
        for (sid, _), dd in zip(seq, km):
            if sid:
                pos.append((sid, dd, n))
                n += 1
        out.append(dict(name=r["name"], start=tmin(r["start"]), end=tmin(r["end"]), hw=r["headway_min"], pos=pos))
    return out, coord


old_routes, stop_coord = build_routes()
for r in old_routes:
    print(f"สาย {r['name']}: {len(r['pos'])} ป้าย, ยาว {r['pos'][-1][1]:.1f} กม. (เส้นตรง)")
''')
M("""
### 8.1.1 แผนที่สายรถเก่าแบบกราฟ

วาดป้ายของสายรถเก่าทั้ง 5 สายเป็นกราฟแบบเดียวกับขั้นที่ 6

- วงกลมเล็ก = ป้ายรถเก่า (ชื่อป้ายตาม `stops.csv`)
- เส้น = ช่วงที่รถวิ่งจากป้ายหนึ่งไปป้ายถัดไป พร้อมระยะเส้นตรง (เมตร)
- สีของเส้น = สีของสาย ถ้าหลายสายวิ่งช่วงเดียวกันจะเป็นสีดำ
- ★ = ต้นสาย

ภาพนี้ช่วยให้เห็นว่าระบบเก่าวิ่งผ่านจุดไหนบ้าง ภาพเล็กด้านล่างแยกให้ดูทีละสาย เทียบกับ 15 จุดของเรา
""")
K('''
lat0, lon0 = points["lat"].mean(), points["lon"].mean()     # same projection as points.csv


def to_xy(lat, lon):
    return (lon - lon0) * 111_320 * math.cos(math.radians(lat0)), (lat - lat0) * 110_574


# unique stop-to-stop segments over all old routes, and which routes use them
seg_routes = {}
for k, r in enumerate(old_routes):
    ids = [s for s, _, _ in r["pos"]]
    for a, b in zip(ids, ids[1:]):
        if a != b:
            seg_routes.setdefault(tuple(sorted((a, b))), set()).add(k)
old_stops = sorted({s for seg in seg_routes for s in seg})
sxy = {s: to_xy(*stop_coord[s]) for s in old_stops}

fig, ax = plt.subplots(figsize=(16, 13))
for (a, b), ks in seg_routes.items():
    (x1, y1), (x2, y2) = sxy[a], sxy[b]
    color = ROUTES["routes"][next(iter(ks))]["color"] if len(ks) == 1 else "black"
    ax.plot([x1, x2], [y1, y2], color=color, lw=2, zorder=1)
    ax.text((x1 + x2) / 2, (y1 + y2) / 2, f"{haversine_km(stop_coord[a], stop_coord[b]) * 1000:.0f}",
            fontsize=7, ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.85), zorder=2)
for s, (x, y) in sxy.items():
    ax.scatter(x, y, s=110, c="white", edgecolors="black", linewidths=1.2, zorder=3)
    ax.annotate(s, (x, y), xytext=(7, 7), textcoords="offset points", fontsize=8, zorder=4,
                bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.8))
for k, r in enumerate(old_routes):
    x, y = sxy[r["pos"][0][0]]
    ax.scatter(x, y, s=500, marker="*", c=ROUTES["routes"][k]["color"], edgecolors="black", zorder=5)
for k, r in enumerate(old_routes):
    ax.plot([], [], color=ROUTES["routes"][k]["color"], lw=3, label=f"route {r['name']}")
ax.plot([], [], color="black", lw=3, label="shared by 2+ routes")
ax.legend(loc="lower left"); ax.set_aspect("equal"); ax.margins(0.03); ax.axis("off")
ax.set_title(f"old timetable: {len(old_stops)} stops, {len(seg_routes)} segments (straight-line metres)")
''')
K('''
def draw_base(ax):
    for typ, c in (("dorm", "tab:blue"), ("building", "tab:orange"), ("depot", "dimgray")):
        p = points[points["type"] == typ]
        ax.scatter(p["x_m"], p["y_m"], s=70, c=c, marker="s" if typ == "depot" else "o", alpha=0.35, zorder=2)
        for _, r in p.iterrows():
            ax.annotate(r["point_id"], (r["x_m"], r["y_m"]), xytext=(4, 4), textcoords="offset points",
                        fontsize=7, alpha=0.6)
    ax.set_aspect("equal"); ax.grid(alpha=.3)


def draw_route(ax, k, lw=2.0):
    r, color = old_routes[k], ROUTES["routes"][k]["color"]
    xs, ys = zip(*[sxy[s] for s, _, _ in r["pos"]])
    ax.plot(xs, ys, "-", color=color, lw=lw, alpha=0.85, zorder=3)
    ax.scatter(xs, ys, s=12, c="black", zorder=4)
    ax.scatter(xs[:1], ys[:1], s=180, marker="*", c=color, edgecolors="black", zorder=5)


fig, axes = plt.subplots(2, 3, figsize=(18, 11))
axes = axes.ravel()
for k, r in enumerate(old_routes):
    draw_base(axes[k]); draw_route(axes[k], k)
    src = ROUTES["routes"][k]
    axes[k].set_title(f"route {r['name']}  ({src['start']}-{src['end']}, every {src['headway_min'][0]}-{src['headway_min'][1]} min)")
draw_base(axes[5])
for k in range(len(old_routes)):
    draw_route(axes[5], k, lw=1.5)
axes[5].set_title("all 5 old routes with our 15 points (faint)")
plt.tight_layout()
''')

M("""
### 8.2 นักศึกษาเดินไปป้ายเก่าป้ายไหนได้บ้าง

สำหรับแต่ละจุด (ป้ายหอหรือตึก) หาป้ายเก่าทั้งหมดที่อยู่ในรัศมี 500 ม. พร้อมเวลาเดิน (นาที)
""")
K('''
pcoord = {p: (r.lat, r.lon) for p, r in points.set_index("point_id").iterrows()}
near = {p: {s: haversine_km(c, stop_coord[s]) / WALK * 60
            for s in stop_coord if haversine_km(c, stop_coord[s]) <= WALK_MAX_KM}
        for p, c in pcoord.items()}

# trips as (day index, dorm stop, building, class start in minutes), ordered by student then day
t_sorted = trips.assign(d=trips["day"].map(DAY_COLS.index)).sort_values(["student_id", "d"])
old_trips = [(t.d, t.stop, t.building, tmin(t.start)) for t in t_sorted.itertuples()]
print("N =", len(old_trips))
pd.Series({p: len(v) for p, v in near.items()}, name="old stops within 500 m").to_frame().T
''')
M("""
### 8.3 จำลอง 1 รอบ (Sequential Random)

1. สุ่มความถี่ของแต่ละสายในช่วงบนป้าย และสุ่มเวลาจอดป้าย แล้วสร้างรถทุกคันของวัน (1 คันต่อรอบ)
2. หาทุกวิธีที่เดินทางจากหอไปตึกได้ (ขึ้นคันไหน ขึ้นป้ายไหน ลงป้ายไหน) พร้อมเวลาถึงตึก
3. ทำทีละวัน: นักศึกษาสุ่มเลือกรอบที่ถึงตึก 5–10 นาทีก่อนเรียน ถ้าไม่มีให้ขึ้นรอบที่ถึงช้าสุดที่ยังไม่สาย (รอบสำรอง)
4. ให้ขึ้นรถตามลำดับเวลา ถ้าคันนั้นเต็มให้ไปคันถัดไป
5. **สาย** = ถึงตึกช้ากว่าเวลาเริ่มเรียน − 5 นาที หรือไม่มีคันไหนพาไปได้ และ **E** = นาทีที่รอเกิน 10 นาทีก่อนเรียน
""")
K('''
def run_old(seed, routes, near, trips):
    rng = np.random.default_rng(seed)
    dwell = rng.uniform(*DWELL_S) / 60
    buses = []                                   # (route index, departure time)
    for k, r in enumerate(routes):
        hw = int(rng.integers(r["hw"][0], r["hw"][1] + 1))
        buses += [(k, t) for t in departures(r["start"], r["end"], hw)]

    def at(k, t0, p):                            # time the bus reaches stop p of route k
        _, km, n = routes[k]["pos"][p]
        return t0 + km / SPEED * 60 + n * dwell

    # every way to ride from dorm stop o to building b: (leave dorm, reach building, bus, board idx, alight idx)
    opts = {}
    for o, b in {(o, b) for _, o, b, _ in trips}:
        lst = []
        for bus, (k, t0) in enumerate(buses):
            pos = routes[k]["pos"]
            for i, (si, _, _) in enumerate(pos):
                if si not in near[o]:
                    continue
                for j in range(i + 1, len(pos)):
                    sj = pos[j][0]
                    if sj in near[b]:
                        lst.append((at(k, t0, i) - near[o][si], at(k, t0, j) + near[b][sj], bus, i, j))
        opts[(o, b)] = sorted(lst)

    late, early = 0, 0.0
    for day in range(5):
        load = {}                                # (bus, road segment) -> people on board
        todo = []
        for n in rng.permutation(len(trips)):
            dd, o, b, s = trips[n]
            if dd != day:
                continue
            lst = opts[(o, b)]
            ok = [i for i, x in enumerate(lst) if s - 10 <= x[1] <= s - 5]   # reach the building 5-10 min early
            on_time = [i for i, x in enumerate(lst) if x[1] <= s - 5]
            if ok:
                first_ok = int(rng.choice(ok))                               # one ride in the window, at random
            elif on_time:
                first_ok = max(on_time, key=lambda i: lst[i][1])             # fallback: latest ride still on time
            else:
                first_ok = None
            todo.append((lst[first_ok][0] if first_ok is not None else 1e9, n, first_ok))
        for _, n, first_ok in sorted(todo):                           # board in time order
            s, lst = trips[n][3], opts[trips[n][1:3]]
            got = next((x for x in (lst[first_ok:] if first_ok is not None else [])
                        if all(load.get((x[2], g), 0) < CAP for g in range(x[3], x[4]))), None)
            if got is None:                       # no ride at all
                late += 1
                continue
            for g in range(got[3], got[4]):
                load[(got[2], g)] = load.get((got[2], g), 0) + 1
            if got[1] > s - 5:
                late += 1
            elif s - got[1] > 10:
                early += s - got[1] - 10            # minutes waited beyond 10 min before class
    return late, early
''')
M("### 8.4 รัน 10 รอบ (seed 0–9) ใช้เวลาประมาณ 1 นาที")
K('''
print("▶ ขั้นที่ 8: จำลองตารางเก่า 10 รอบ ...")
rates, waits = [], []
for seed in range(10):
    late, early = run_old(seed, old_routes, near, old_trips)
    rates.append(late / len(old_trips)); waits.append(early)
    print(f"   รอบที่ {seed + 1}/10 (seed {seed}): สาย {late:5d} ครั้ง  สัดส่วน {late / len(old_trips):.3f}"
          f"  รอเกิน {early / len(old_trips):.1f} นาที/ครั้ง")
old_late, old_E = pd.Series(rates), pd.Series(waits)
print(f"   เฉลี่ย {old_late.mean():.3f}  SD {old_late.std():.3f}  ต่ำสุด {old_late.min():.3f}  สูงสุด {old_late.max():.3f}")
print(f"   รอเกิน 10 นาที เฉลี่ย {old_E.mean() / len(old_trips):.2f} นาทีต่อครั้ง")
''')

M("""
### 8.5 What-if: ถ้าตารางเก่ามีรถวนสายละ 6 คัน

รันจาก terminal: `python3 scripts/old_timetable.py 6` (ประมาณ 4 นาที จึงไม่รันใน notebook)

- ใช้ป้าย เส้นทาง และเวลาให้บริการเดิม แต่แต่ละสายมีรถ 6 คัน (รวม 30 คัน) วิ่งวนไม่หยุด
- รถมาทุก = เวลาวิ่ง 1 รอบ ÷ 6 ≈ 2.2–3.4 นาที รวม 1,283 รอบ/วัน
- ผล 10 seed: คนสาย **5.5%** (SD 0.9%) คนที่สายทั้งหมดมาจากรถเต็มช่วงคาบ 09:30 (ตัดความจุทิ้งแล้วสายเป็น 0)
- ข้อสรุป: เพิ่มรถอย่างเดียวไม่พอ ต้องจัดเส้นทางและเวลาให้ตรงช่วงที่คนต้องการ
- ข้อควรระวัง: เวลาวิ่งจากเส้นตรงสั้นกว่าจริง และรถเก่ารับทุกคนทุกคณะ จึงไม่ควรเทียบจำนวนรอบกับระบบใหม่ตรง ๆ
""")

M("""
## ขั้นที่ 9: Z ของตารางเก่า

    Z = λ1 · (L + 0.5 · E / 60) / N + λ2 · (B − B_min) / (B_old − B_min)

รอเกิน 1 ชั่วโมงนับเท่ากับสายครึ่งครั้ง ตารางเก่ามี B = B_old พจน์รอบรถจึงเท่ากับ 1 พอดี ระบบใหม่ต้องได้ Z ต่ำกว่าค่านี้

น้ำหนัก λ1 = 0.7, λ2 = 0.3 หมายความว่ารถ 1 รอบแลกกับคนสายประมาณ 12 คน (≈ 27.4 × 0.3 / 0.7)
ดูเหตุผลในข้อ 6.1 ของ `docs/problem_definition.md`
""")
K('''
print("▶ ขั้นที่ 9: คำนวณ Z ของตารางเก่า")
lam1, lam2 = 0.7, 0.3            # 1 bus round = about 12 late students (docs 6.1)
L_norm = (old_late.mean() * N + 0.5 * old_E.mean() / 60) / N
B_norm = (B_old - B_min) / (B_old - B_min)
Z_old = lam1 * L_norm + lam2 * B_norm
print(f"   N = {N}, B_min = {B_min}, B_old = {B_old}")
print(f"   Z_old = {lam1} x {L_norm:.3f} + {lam2} x {B_norm:.0f} = {Z_old:.3f}")
''')

import ast as _ast

SCRIPTS = "/Users/rattasatonnomdee/Desktop/Uniflow_EV_Final/scripts/"


def src(file, names=None, drop=("ROOT",)):
    """Code of a script without its docstring and imports (optionally only the given top-level names)."""
    text = open(SCRIPTS + file).read()
    out = []
    for node in _ast.parse(text).body:
        if isinstance(node, (_ast.Import, _ast.ImportFrom)):
            continue
        if isinstance(node, _ast.Expr) and isinstance(getattr(node, "value", None), _ast.Constant):
            continue
        name = getattr(node, "name", None)
        if name is None and isinstance(node, _ast.Assign):
            tg = node.targets[0]
            name = tg.id if isinstance(tg, _ast.Name) else (tg.elts[0].id if isinstance(tg, _ast.Tuple) else None)
        if name in drop:
            continue
        if names is not None and name not in names:
            continue
        seg = _ast.get_source_segment(text, node)
        if isinstance(node, (_ast.FunctionDef, _ast.ClassDef)) and node.decorator_list:
            seg = "\n".join("@" + _ast.get_source_segment(text, d) for d in node.decorator_list) + "\n" + seg
        out.append(seg)
    return "\n\n\n".join(out)


M("""
## ขั้นที่ 10: ระบบใหม่ — ตัวจำลองและรูปแบบ solution

ส่วนนี้คือหัวใจของโปรเจกต์ ทุกอัลกอริทึม (GA, PSO, SA, ACO) จะใช้โค้ดชุดนี้ร่วมกัน

- **solution** = สาย 3–5 สาย แต่ละสายมีลำดับจุด (หอก่อน แล้วค่อยตึก) และเวลาออก
- ทุกสายออกจากจุดพักรถศูนย์ประชุม วิ่งเปล่าไปหอแรก และวิ่งเปล่ากลับมาจอดที่ศูนย์ประชุม (C9)
- เวลาออกมี 2 แบบ: **แบบ A** อัลกอริทึมเลือกเอง, **แบบ B** ออกทุก 10 นาทีตายตัว (ตั้ง `UNIFLOW_HEADWAY=10` ก่อนโหลด `model.py`)
  notebook นี้รันแบบ A ส่วนผลของแบบ B อ่านจากโฟลเดอร์ผลในขั้นที่ 11.5
- **ตัวจำลอง** รับ solution แล้วคืนค่า L (คนสาย), B (รอบรถต่อวัน) และ Z

โค้ดชุดเดียวกันอยู่ใน `scripts/model.py`, `scripts/solution.py`, `scripts/simulate.py` และ `scripts/test_simulate.py`
(เซลล์ด้านล่างดึงโค้ดมาจากไฟล์เหล่านี้ตอนสร้าง notebook จึงตรงกันทุกบรรทัด)

### 10.1 ค่าคงที่ของปัญหา และข้อมูลที่ตัวจำลองใช้

`Data` เก็บทุกอย่างที่ต้องใช้ซ้ำ ได้แก่ รหัสจุด, ตารางระยะทาง และการเดินทางไปคาบแรกของแต่ละวัน
""")
K("import os\nfrom dataclasses import dataclass, field\n\n" + src("model.py") + '''


print("▶ ขั้นที่ 10.1: โหลดข้อมูลของระบบใหม่ ...")
data = load_data()
print(f"   {len(data.dorms)} ป้ายหอ, {len(data.blds)} ตึก, N = {data.N}, B_min = {data.B_min}, B_old = {B_OLD}")
''')

M("""
### 10.2 รูปแบบ solution

```
solution = [ สาย1, สาย2, …, สายR ]        R = 3–5
สาย r   = { "dorms": ["Dorm", "Dorm_C1"],          ← ป้ายหอตามลำดับ
            "blds":  ["LC5", "LC4", "SC3"],        ← ตึกตามลำดับ (รถผ่านหอครบแล้วค่อยไปตึก)
            "deps":  [450, 530, 620, 780] }         ← เวลาออก (นาทีนับจากเที่ยงคืน) 450 = 07:30
```

ฟังก์ชันที่ทุกอัลกอริทึมใช้ร่วมกัน:

| ฟังก์ชัน | ทำอะไร |
|---|---|
| `problems(sol)` / `is_valid(sol)` | ตรวจ C1–C4 แล้วบอกว่าผิดข้อไหน |
| `repair(sol)` | ซ่อมให้ถูกเงื่อนไข เช่น จำนวนสาย, เวลาออกให้ลง grid, จุดที่ไม่มีสายผ่านจะถูกแทรกในตำแหน่งที่เพิ่มระยะน้อยที่สุด |
| `random_solution()` | สุ่ม solution ที่ถูกเงื่อนไข (ใช้เป็นจุดเริ่มของอัลกอริทึม) |
| `to_text(sol)` | แสดง solution ให้อ่านง่าย |
""")
K("import copy\n\n" + src("solution.py") + '''


rng = np.random.default_rng(0)
example = random_solution(data, rng)
print(to_text(example))
print("valid:", is_valid(example, data))

broken = [{"dorms": ["Dorm", "Dorm", "XX"], "blds": [], "deps": [455, 999, 600, 600]}]
print("\\nsolution ที่ผิด:", problems(broken, data)[:4], "...")
print("หลังซ่อม:\\n" + to_text(repair(broken, data, rng)))
''')

M("""
### 10.3 ตัวจำลอง (Sequential Random)

`evaluate(sol)` ทำงานตามลำดับนี้

1. **เวลาวิ่ง:** แต่ละสาย เวลาถึงแต่ละจุด = ระยะสะสม ÷ 30 กม./ชม. + เวลาจอด 15–20 วินาทีที่ป้ายก่อนหน้า
   เวลาครบรอบ = ถึงตึกสุดท้าย + จอด + วิ่งเปล่ากลับป้ายแรก
2. **ทางเลือก:** ทุกคู่ (ป้ายหอ, ตึก) หาทุกรอบของทุกสายที่ผ่านทั้งสองจุด
3. **จำนวนคันต่อรอบ (m):**
   - นักศึกษาที่มีรอบในช่วง 5–10 นาที k รอบ นับเป็น 1/k คนในแต่ละรอบ (ถ้าไม่มีนับ 1 คนในรอบสำรอง) แล้วดูวันที่คนอยากขึ้นมากที่สุด
   - m = ⌈คน ÷ 35⌉ อย่างน้อย 1 คัน (รอบที่อยู่ในตารางต้องวิ่ง)
   - ไม่เกิน 5 คันต่อสาย (C7) และไม่เกิน 30 คันรวม (C6) โดยนับรถที่ยังวิ่งไม่ครบรอบด้วย
   - ตารางเหมือนกันทุกวัน
4. **จำลองทีละวัน ทีละ seed:**
   - นักศึกษาต้องการรอบของสายใดก็ได้ที่ถึงตึก **5–10 นาทีก่อนเรียน** ถ้ามีหลายรอบสุ่มเลือก 1 รอบ (Sequential Random)
   - ถ้าไม่มี ให้ขึ้นรอบที่ถึงช้าที่สุดแต่ยังไม่สาย (รอบสำรอง) ไม่สาย แต่ถึงเร็วเกิน (C8 แบบ soft)
   - ขึ้นรถตามลำดับเวลา ถ้ารอบนั้นเต็มให้ไปรอบถัดไป
   - **สาย** = ถึงตึกช้ากว่าเวลาเรียน − 5 นาที หรือไม่มีรอบเลย
   - **E** = นาทีที่รอเกิน 10 นาทีก่อนเรียน รวมทุกคน
5. **ผลลัพธ์:** B = Σ m, L = ค่าเฉลี่ยของคนสาย (5 วัน) จากทุก seed และ
   Z = 0.7 · (L + 0.5 · E / 60) / N + 0.3 · (B − B_min) / (B_old − B_min)   (รอเกิน 1 ชม. = สายครึ่งครั้ง)

ตอนอัลกอริทึมค้นหาใช้ seed 0, 1, 2 เหมือนกันทุก solution จะได้เทียบกันได้ ตอนสรุปผลสุดท้ายใช้ 10 seed

ทุกสายผ่านหอครบก่อนแล้วค่อยไปตึก คนบนรถจึงมากที่สุดตอนออกจากหอสุดท้าย ความจุของรอบหนึ่งจึงเท่ากับ 35 × m
""")
K(src("simulate.py"))

M("""
### 10.4 ทดสอบกับกรณีเล็กที่คิดมือได้

โลกเล็ก ๆ: มีป้ายหอ A กับตึก X ห่างกัน 1.5 กม. ขับ 3 นาที บวกจอดป้าย A อีก 15–20 วินาที
รถที่ออก 07:30 จึงถึง X ประมาณ 07:33.3 ใช้ได้กับคาบที่เริ่ม 07:38–07:43

| กรณี | คิดมือ |
|---|---|
| 3 คน เรียน 07:40 | ถึงก่อน 6.7 นาที อยู่ในช่วง → ทันหมด, ใช้ 1 คัน |
| 3 คน เรียน 07:35 | รถถึง 07:33 ช้ากว่า 07:30 → สายหมด 3 คน |
| 3 คน เรียน 08:00 | รถถึงก่อน 26.7 นาที ไม่มีรอบในช่วง → ขึ้นรอบนี้เป็นรอบสำรอง → ไม่สาย แต่รอเกินคนละ 16.7 นาที → E ≈ 50 นาที |
| 200 คน เรียน 07:40 | ต้องใช้ 6 คัน แต่สายหนึ่งใช้ได้ไม่เกิน 5 คัน → 175 ที่นั่ง → สาย 25 คน |
| 40 คน | 2 คัน (35 + 5) ไม่มีใครสาย |
| ออก 07:30 และ 07:40, 200 คน เรียน 07:50 | ใช้ได้แค่ 07:40 (07:30 ถึงก่อน 16.7 นาที), 07:30 ยังวิ่ง 1 คัน → B = 6 และสาย 25 คน |
| 7 สาย สายละ 5 คัน | ต้องใช้ 35 คัน แต่มีรถรวม 30 คัน → B = 30 |
""")
K(src("test_simulate.py").replace("simulate.", ""))   # in the notebook the simulator's settings are plain variables

M("""
### 10.5 สุ่ม solution 1,000 ชุดบนข้อมูลจริง

ใช้ดูว่าตัวจำลองเร็วพอไหม และใช้เป็น **random baseline** ว่าถ้าแค่สุ่มเฉย ๆ จะได้ Z เท่าไร
อัลกอริทึมต้องทำได้ดีกว่านี้

ขั้นนี้ใช้เวลาประมาณ 30 วินาที
""")
K('''
import time

print("▶ ขั้นที่ 10.5: สุ่ม solution 1,000 ชุด ...")
rng = np.random.default_rng(0)
sols = [random_solution(data, rng) for _ in range(1000)]
print("   ถูกเงื่อนไขทุกชุด:", all(is_valid(s, data) for s in sols))

t0 = time.time()
rand = pd.DataFrame([evaluate(s, data) for s in sols])
print(f"   ใช้เวลา {(time.time() - t0) / len(sols) * 1000:.0f} ms ต่อ solution (3 seed)")
rand.describe().round(3)
''')
K('''
fig, ax = plt.subplots(1, 3, figsize=(15, 3.5))
rand["Z"].plot.hist(bins=40, ax=ax[0], title="Z of 1,000 random solutions")
ax[0].axvline(Z_old, color="red", ls="--", label=f"old timetable {Z_old:.3f}"); ax[0].legend()
rand["late_rate"].plot.hist(bins=40, ax=ax[1], title="late rate (L/N)")
ax[1].axvline(old_late.mean(), color="red", ls="--", label=f"old {old_late.mean():.3f}"); ax[1].legend()
rand["B"].plot.hist(bins=40, ax=ax[2], title="bus rounds per day (B)")
ax[2].axvline(B_min, color="green", ls="--", label=f"B_min {B_min}"); ax[2].legend()
plt.tight_layout()
''')
M("solution สุ่มที่ดีที่สุด และรายละเอียดจากการจำลอง 10 seed:")
K('''
best = sols[int(rand["Z"].idxmin())]
print(to_text(best))
r = evaluate(best, data, seeds=SEEDS_FINAL, detail=True)
print(f"\\nZ = {r['Z']:.3f}  คนสาย {r['late_rate']:.1%}  B = {r['B']} รอบ/วัน")
print(f"รถที่ใช้ {r['buses']} คัน (ต่อสาย {r['buses_per_route']})  รอบต่อคัน {r['rounds_per_bus']}  ที่นั่งถูกใช้ {r['seat_use']:.0%}")
pd.DataFrame({"route": [k for k, _ in r["deps"]], "depart": [f"{t // 60:02d}:{t % 60:02d}" for _, t in r["deps"]],
              "want (worst day)": r["want"], "buses m": r["m"]})
''')

M("""
## ขั้นที่ 11: อัลกอริทึม

ทุกอัลกอริทึมใช้รูปแบบ solution, `repair` และ `evaluate` จากขั้นที่ 10 และได้งบเท่ากัน
คือประเมิน solution ได้ 2,000 ครั้งต่อการรัน (solution ที่ซ้ำไม่นับ)

โค้ดชุดเดียวกันอยู่ใน `scripts/moves.py`, `scripts/algorithms.py` และ `scripts/run_experiment.py`

### 11.1 การเปลี่ยน solution ทีละนิด (moves)

ใช้ใน SA, GA (mutation) และ PSO ทุก move จะคืน solution ใหม่ที่ผ่าน `repair` แล้ว จึงถูกเงื่อนไขเสมอ
""")
K(src("moves.py") + '''


rng = np.random.default_rng(1)
s = random_solution(data, rng)
print("ก่อน:\\n" + to_text(s))
print("\\nหลัง swap_order:\\n" + to_text(swap_order(s, data, rng)))
''')

M("""
### 11.2 อัลกอริทึม 5 ตัว

| | หลักการ |
|---|---|
| **RS** | สุ่ม solution ใหม่เรื่อย ๆ เป็นเส้นฐาน |
| **SA** | ทำ move ทีละครั้ง ถ้าแย่ลงยังรับได้ด้วยความน่าจะเป็น e^(−ΔZ/T) และค่อย ๆ ลด T |
| **GA** | chromosome = solution ทั้งชุด, crossover = ลูกได้สายทั้งสายจากพ่อและแม่, mutation = 1 move |
| **PSO** | particle คัดลอกสายจาก best ของตัวเอง (c1) และ best ของฝูง (c2) แล้วสุ่ม move (w) |
| **ACO** | มดสร้างสายทีละจุดตาม pheromone(i→j)^α × (1/ระยะ)^β และเลือกเวลาออกตามความน่าจะเป็นที่เรียนรู้ |

`Budget` นับจำนวนครั้งที่ประเมิน จำ solution ที่ดีที่สุด และเก็บประวัติไว้วาดกราฟ convergence
""")
K("import copy\n\n" + src("algorithms.py"))

M("""
### 11.3 ลองรันสั้น ๆ (งบ 300 ครั้ง) ให้เห็นว่าทุกตัวทำงาน

การทดลองจริงใช้งบ 2,000 ครั้ง รัน 10 ครั้งต่ออัลกอริทึม ด้วย `python3 scripts/run_experiment.py 2000 10`
(ใช้เวลานาน จึงรันจาก terminal แล้วอ่านผลในขั้นที่ 13 โค้ดที่ใช้รันอยู่ในขั้นที่ 13.6)
""")
K('''
print("▶ ขั้นที่ 11.3: ลองรันทุกอัลกอริทึม งบ 300 ครั้ง ...")
for name, f in ALGORITHMS.items():
    t0 = time.time()
    r = f(data, 300, 0)
    print(f"   {name:4s} Z = {r['Z']:.4f}  ({len(r['history'])} ครั้ง, {time.time() - t0:.0f} วินาที)")
''')

M("""
## ขั้นที่ 12: Trade-off ของน้ำหนัก λ1 (โมเดลก่อนเพิ่มจุดพักรถ)

รันการทดลองด้วย λ1 = 0.5, 0.7 และ 0.9 (`python3 scripts/run_experiment.py 2000 10 0.5`)
ชุดนี้รันก่อนเพิ่มจุดพักรถ (v3) ทั้ง 3 ค่า จึงเทียบกันเองได้ ทีมดูกราฟนี้แล้วเลือก 0.7 เพราะ 0.5 ต่างจาก 0.7 มาก แต่ 0.9 ต่างจาก 0.7 น้อย
ดูว่าถ้าให้ความสำคัญกับคนทันมากขึ้นหรือน้อยลง คนสายกับรอบรถเปลี่ยนไปอย่างไร

Z ของแต่ละ λ ใช้สูตรต่างกัน จึงเทียบกันข้าม λ ไม่ได้ ให้ดูคนสายกับรอบรถแทน
""")
K('''
print("▶ ขั้นที่ 12: trade-off ...")
sets = {"0.5": ROOT / "results" / "experiment_v3_lambda_0.5", "0.7": ROOT / "results" / "experiment_v3_free_departures",
        "0.9": ROOT / "results" / "experiment_v3_lambda_0.9"}
rows = []
for lam, folder in sets.items():
    if not (folder / "runs.csv").exists():
        print(f"   ยังไม่มีผลของ λ1 = {lam} (รัน python3 scripts/run_experiment.py 2000 10 {lam})")
        continue
    r = pd.read_csv(folder / "runs.csv")
    r = r[r.algo != "RS"]
    for a, g in r.groupby("algo"):
        rows.append(dict(lambda1=lam, algo=a, late=g.late_rate.mean(), wait=g.early_min_per_trip.mean(), B=g.B.mean()))
trade = pd.DataFrame(rows)
if len(trade):
    fig, ax = plt.subplots(figsize=(8, 5))
    for a, g in trade.groupby("algo"):
        ax.plot(g.B, g.late * 100, "o-", label=a)
        for _, x in g.iterrows():
            ax.annotate(f"λ1={x.lambda1}", (x.B, x.late * 100), xytext=(4, 4), textcoords="offset points", fontsize=8)
    ax.set_xlabel("bus rounds per day (B)"); ax.set_ylabel("late (%)"); ax.legend(); ax.grid(alpha=.3)
    ax.set_title("trade-off: more weight on lateness -> more bus rounds")
trade.round(3)
''')


M("""
## ขั้นที่ 13: แบบ D (ผลหลัก) — routing อย่างเดียว

คำถามหลักของงาน: **เมื่อรถและตารางเวลาเท่ากัน อัลกอริทึมไหนจัดเส้นทางได้ดีที่สุด**

| กติกา | ค่า |
|---|---|
| จำนวนสาย | ล็อก 5 สาย |
| รถ | สายละ 6 คัน (รวม 30 คัน) แต่ละสายใช้เฉพาะรถของตัวเอง (เลข สาย-คัน เช่น 4-3) |
| ตารางเวลา | ล็อก: ทุกสายออกจากศูนย์ประชุมทุก 10 นาที 07:30–16:20 (54 รอบ) |
| รถต่อรอบ | ปกติ 1 คัน รอบที่คนเยอะปล่อยรถว่างของสายนั้นเพิ่มได้ (ไม่เกิน 6 คันของสาย) |
| ถ้ารถเต็ม | รอคันหลัง |
| อัลกอริทึมเลือก | **เส้นทางอย่างเดียว**: แต่ละสายแวะหอไหน ตึกไหน เรียงลำดับอย่างไร |

รอบรถแทบคงที่ (routing เปลี่ยนไม่ได้) จึงวัดต้นทุนด้วย **ระยะทาง**:

    Z = 0.7 · (L + 0.5·E/60) / N  +  0.3 · D / D_old

- D = กิโลเมตรที่รถวิ่งรวมต่อวัน (ทุกคันทุกรอบ ตั้งแต่ออกจนกลับศูนย์ประชุม)
- D_old = 1,129.9 กม./วัน ของตารางเก่า (204 รอบ × ความยาว 1 วงของแต่ละสาย)
- 1 กม./วัน ≈ คนสาย 1.8 ครั้ง

รันด้วย `UNIFLOW_ROUTING_ONLY=1 python3 scripts/run_experiment.py 2000 10` ผลอยู่ใน `results/experiment_depot_routing_only/`
ใน notebook นี้ เปิดกติกาแบบ D ชั่วคราวด้วยตัวแปร `ROUTING_ONLY` ฯลฯ ตอนคำนวณ แล้วคืนค่าเดิม (ฟังก์ชัน `version_D()` ด้านล่าง)
""")
M("""
### 13.0 ฟังก์ชันที่ใช้ในขั้นนี้

- `holm` ปรับ p-value เมื่อทดสอบหลายคู่ (จาก `scripts/stats.py`)
- `stops_of`, `assign_buses`, `bus_duties`, `timetable` ทำตารางเดินรถ (จาก `scripts/timetable.py`)
- `show_table` แสดงตารางเป็นสี, `preview` แสดงหน้า PDF/HTML ในกรอบ
""")
K("import html as _html\nimport itertools\nimport subprocess\nimport sys\nfrom scipy import stats\nfrom IPython.display import HTML\n\n"
  + src("stats.py", names=["holm"]) + "\n\n\n"
  + src("timetable.py", names=["hhmm", "stops_of", "assign_buses", "bus_duties", "timetable"]) + '''


from IPython.display import Markdown, display

ROUTE_COLORS = ["#1f6fb2", "#d9480f", "#2b8a3e", "#862e9c", "#c2255c"]


def show_table(t, color):
    """Show one route's timetable read left to right: depot columns grey, dorm blue, building green,
    bus number column yellow. One row = one bus doing one round."""
    def col_style(col):
        name = col.name
        # every cell gets its own background AND text colour, so it reads the same in light and dark themes
        if "(ออก)" in name or name.startswith("กลับ"):
            css = "background-color:#e9ecef;color:#212529;font-weight:bold"
        elif name in ("จำนวนคัน", "รถคันที่"):
            css = "background-color:#fff3bf;color:#212529;font-weight:bold"
        elif name == "รอบที่":
            css = "background-color:#ffffff;color:#212529;font-weight:bold"
        elif name in data.dorms:                        # dorm = blue, building = green (no text label)
            css = "background-color:#ffffff;color:#1864ab;font-weight:600"
        else:
            css = "background-color:#ffffff;color:#2b8a3e;font-weight:600"
        return [css] * len(col)
    return (t.style.apply(col_style, axis=0)
             .set_table_styles([{"selector": "th.col_heading", "props": f"background-color:{color};color:white"},
                                {"selector": "td, th", "props": "text-align:center;padding:3px 6px"}]))


pages = {}                       # exported pages to preview (filled in 13.3)


def preview(name, height=650):
    """Show an exported page inside a frame, so its own styles do not change the notebook."""
    return HTML(f'<iframe srcdoc="{_html.escape(pages[name])}" style="width:100%;height:{height}px;'
                f'border:1px solid #ccc;border-radius:6px"></iframe>')


pxy = points.set_index("point_id")[["x_m", "y_m"]]
print("▶ ขั้นที่ 13.0: โหลดฟังก์ชันที่ใช้ในขั้นที่ 13 แล้ว (holm, timetable, show_table, preview)")
''')

K('''
from contextlib import contextmanager


@contextmanager
def version_D():
    """Switch the simulator to the rules of version D for a block of code, then switch back."""
    global ROUTING_ONLY, ONE_BUS_PER_DEP, EARLIER_IF_FULL, BUS_PER_ROUTE
    saved = (ROUTING_ONLY, ONE_BUS_PER_DEP, EARLIER_IF_FULL, BUS_PER_ROUTE)
    ROUTING_ONLY, ONE_BUS_PER_DEP, EARLIER_IF_FULL, BUS_PER_ROUTE = True, False, False, 6
    try:
        yield
    finally:
        ROUTING_ONLY, ONE_BUS_PER_DEP, EARLIER_IF_FULL, BUS_PER_ROUTE = saved


print("▶ ขั้นที่ 13.1: ผลแบบ D (งบ 2,000 ครั้ง × 10 การรัน) ...")
RES_D = ROOT / "results" / "experiment_depot_routing_only"
runs_D = pd.read_csv(RES_D / "runs.csv")
gD = runs_D.groupby("algo")
summary_D = pd.DataFrame({"Z": gD.Z.mean(), "Z_sd": gD.Z.std(), "late %": gD.late_rate.mean() * 100,
                          "km / day": gD.km.mean(), "extra wait (min/trip)": gD.early_min_per_trip.mean(),
                          "bus rounds": gD.B.mean(), "buses used": gD.buses.mean()}).sort_values("Z").round(3)
summary_D.loc["old timetable"] = [round(Z_old, 3), None, round(old_late.mean() * 100, 1), 1129.9,
                                  round(old_E.mean() / N, 2), B_old, None]
summary_D
''')
K('''
order_D = runs_D.groupby("algo")["Z"].mean().sort_values().index
fig, ax = plt.subplots(1, 3, figsize=(17, 4))
ax[0].boxplot([runs_D[runs_D.algo == a].Z for a in order_D], labels=list(order_D)); ax[0].set_title("final Z (10 runs)")
hist_D = pd.read_csv(RES_D / "histories.csv")
for a in order_D:
    h = hist_D[hist_D.algo == a].groupby("eval")["best_Z"].mean()
    ax[1].plot(h.index, h.values, label=a)
ax[1].set_xlabel("evaluations"); ax[1].set_title("convergence"); ax[1].legend()
for a in order_D:
    r = runs_D[runs_D.algo == a]
    ax[2].scatter(r.km, r.late_rate * 100, label=a, alpha=.7)
ax[2].set_xlabel("km per day"); ax[2].set_ylabel("late %"); ax[2].set_title("each run: distance vs late"); ax[2].legend()
plt.tight_layout()
''')

M("""
### 13.2 ทดสอบทางสถิติ (แบบ D)

เหมือนขั้นที่ 12.1: Friedman ทั้งหมดพร้อมกัน แล้ว Wilcoxon ทีละคู่ปรับด้วย Holm
แสดง 2 ชุด: รวม RS (เส้นฐาน) และ 4 อัลกอริทึมหลักอย่างเดียว
""")
K('''
print("▶ ขั้นที่ 13.2: สถิติแบบ D ...")
table_D = runs_D.pivot(index="seed", columns="algo", values="Z")
for label, t in (("ทุกตัว (รวม RS)", table_D), ("4 อัลกอริทึมหลัก", table_D.drop(columns="RS"))):
    chi2, p = stats.friedmanchisquare(*[t[a] for a in t.columns])
    print(f"   {label}: Friedman chi2 = {chi2:.2f}, p = {p:.1e}, อันดับเฉลี่ย {t.rank(axis=1).mean().sort_values().round(1).to_dict()}")
rows = []
ranks_D = table_D.rank(axis=1).mean().sort_values()
for a, b in itertools.combinations(ranks_D.index, 2):
    w, pw = stats.wilcoxon(table_D[a], table_D[b])
    rows.append(dict(A=a, B=b, A_better_in=int((table_D[a] < table_D[b]).sum()), p=pw))
pairs_D = pd.DataFrame(rows)
pairs_D["p_holm"] = holm(list(pairs_D["p"]))
pairs_D["significant"] = pairs_D["p_holm"] < 0.05
pairs_D.round(4)
''')

M("""
### 13.3 ตารางเดินรถแบบ D

คำตอบที่ดีที่สุดของแต่ละอัลกอริทึม (ตารางเต็มของทุกตัวอยู่ใน `results/experiment_depot_routing_only/timetables/<ALGO>/`)
ด้านล่างแสดงตารางเต็มของคำตอบที่ดีที่สุดรวม: 1 แถว = รถ 1 คันวิ่ง 1 รอบ, รถคันที่ = เลข สาย-คัน

**การจัดคนขับ (ทีมเลือก):** รถ 6 คันของแต่ละสายสลับกันออกตามลำดับ 1 → 2 → … → 6 → 1 (ข้ามคันที่ยังไม่กลับ)
เช่น สาย 2: คัน 2-1 ออก 07:30, 2-2 ออก 07:40, …, 2-6 ออก 08:10 แล้ว 2-1 ออกอีกครั้ง 08:20
แต่ละคันจึงวิ่งประมาณ 9–11 รอบต่อวัน และได้พักที่ศูนย์ประชุมระหว่างรอบ (ช่อง "พักสั้นสุด" ในตารางรถแต่ละคัน)
แลกกับต้องมีคนขับครบ 30 คน ถึงรถที่วิ่งพร้อมกันสูงสุดจะมีประมาณ 21 คัน
""")
K('''
print("▶ ขั้นที่ 13.3: ตารางเดินรถแบบ D ...")
best_all_D = json.load(open(RES_D / "best.json"))
rows = []
with version_D():
    for algo, row in (runs_D.sort_values("Z").groupby("algo").head(1).set_index("algo").loc[order_D].iterrows()):
        sol_d = best_all_D[f"{algo}_{int(row.seed)}"]
        r = evaluate(sol_d, data, seeds=SEEDS_FINAL, detail=True)
        rows.append(dict(algo=algo, seed=int(row.seed), Z=round(r["Z"], 3), late=f"{r['late_rate']:.1%}",
                         km=round(r["D"]), bus_rounds=r["B"], buses=r["buses"], buses_per_route=r["buses_per_route"]))
    display(pd.DataFrame(rows).set_index("algo"))

    key_D = runs_D.sort_values("Z").iloc[0]
    top_D = best_all_D[f"{key_D.algo}_{int(key_D.seed)}"]
    tables_D, d_D = timetable(top_D, data)
    duties_D = bus_duties(top_D, data, assign_buses(top_D, data, d_D)[0])
print(f"   คำตอบที่ดีที่สุดรวม: {key_D.algo} seed {int(key_D.seed)} | Z {d_D['Z']:.3f} | สาย {d_D['late_rate']:.1%} | "
      f"{d_D['D']:,.0f} กม./วัน | {d_D['B']} คัน-รอบ | หมุนเวียนรถ {len(duties_D)} คัน (วิ่งพร้อมกันสูงสุด {d_D['buses']} คัน)")
for k, t in tables_D.items():
    rt = top_D[k - 1]
    display(Markdown(f"#### สาย {k}: {' → '.join(rt['dorms'])} → {' → '.join(rt['blds'])}  ({len(t)} คัน-รอบ/วัน)"))
    display(show_table(t, ROUTE_COLORS[(k - 1) % len(ROUTE_COLORS)]))
display(Markdown(f"#### รถแต่ละคันวิ่งรอบไหนบ้าง ({len(duties_D)} คัน)"))
display(duties_D.style.set_properties(**{"text-align": "center", "background-color": "#ffffff", "color": "#212529"})
        .set_properties(subset=["จำนวนรอบ"], **{"background-color": "#fff3bf", "color": "#212529", "font-weight": "bold"}))
''')
K('''
print("▶ ขั้นที่ 13.3: สร้างไฟล์ตารางพร้อมใช้ของแบบ D (PDF/HTML/Excel ทุกอัลกอริทึม) ...")
res = subprocess.run([sys.executable, str(ROOT / "scripts" / "export_timetable.py"), str(RES_D), "all"],
                     capture_output=True, text=True, cwd=ROOT / "scripts")
print("  ", sum(line.startswith("saved") for line in res.stdout.splitlines()), "ไฟล์")
pages[RES_D.name] = (RES_D / "timetable_print.html").read_text(encoding="utf-8")
preview(RES_D.name)
''')

M("""
### 13.4 แผนที่เส้นทางแบบ D

- **ซ้าย:** สายรถใหม่ของคำตอบที่ดีที่สุดรวม เส้นประ = รถวิ่งเปล่าจากและกลับศูนย์ประชุม (สี่เหลี่ยมสีเทา)
- **ขวา:** สายรถเก่า 5 สาย บนตำแหน่งเดียวกัน
""")
K('''
fig, axes = plt.subplots(1, 2, figsize=(20, 8))
ax = axes[0]
draw_base(ax)
for k, r in enumerate(top_D):
    seq = r["dorms"] + r["blds"]
    c = ROUTE_COLORS[k % len(ROUTE_COLORS)]
    off = (k - (len(top_D) - 1) / 2) * 12
    for a, b in zip(seq, seq[1:]):
        (x1, y1), (x2, y2) = pxy.loc[a] + off, pxy.loc[b] + off
        ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="->", color=c, lw=2, alpha=.85))
    for a, b in ((data.depot, seq[0]), (seq[-1], data.depot)):
        (x1, y1), (x2, y2) = pxy.loc[a] + off, pxy.loc[b] + off
        ax.plot([x1, x2], [y1, y2], ls="--", color=c, lw=1, alpha=.5)
    ax.plot([], [], color=c, lw=3, label=f"สาย {k + 1}: " + " → ".join(seq))
ax.legend(loc="lower left", fontsize=8); ax.set_title(f"version D: best routes ({key_D.algo} seed {int(key_D.seed)})")
draw_base(axes[1])
for k in range(len(old_routes)):
    draw_route(axes[1], k, lw=1.5)
axes[1].set_title("old timetable: 5 routes")
plt.tight_layout()
''')

M("""
### 13.5 เทียบทุกแบบ (คำตอบของ SA, เฉลี่ย 10 การรัน)

| แบบ | อัลกอริทึมเลือก | ล็อกไว้ |
|---|---|---|
| A | เส้นทาง + เวลาออก + จำนวนสาย | ปล่อยหลายคันต่อรอบได้ (≤ 5 คัน/สาย) |
| B | เส้นทาง + จำนวนสาย | ออกทุก 10 นาที, ปล่อยหลายคันได้ (≤ 10 คัน/สาย) |
| C | เส้นทาง + เวลาออก | 5 สาย × 6 คัน, รอบละ 1 คัน, ถ้ารถเต็มขึ้นคันก่อนหน้าได้ |
| **D** | **เส้นทางอย่างเดียว** | **5 สาย × 6 คัน, ออกทุก 10 นาที, ปล่อยรถว่างของสายเพิ่มได้, ถ้ารถเต็มรอคันหลัง** |
| D รอบแรก | เส้นทางอย่างเดียว | เหมือน D แต่รอบละ 1 คันเสมอ (เก็บไว้เทียบ) |

Z ของแบบ D ใช้ระยะทาง ส่วนแบบอื่นใช้คัน-รอบ จึงเทียบ Z ข้ามแบบไม่ได้ ให้ดูคนสาย ระยะทาง และรอบรถแทน
""")
K('''
versions = {"A": "experiment_depot_free_departures", "B": "experiment_depot_headway_10",
            "C": "experiment_depot_fleet6_1bus", "D (main)": "experiment_depot_routing_only",
            "D first try (1 bus)": "experiment_depot_routing_only_v1_1bus"}
rows = []
for v, folder in versions.items():
    f = ROOT / "results" / folder / "runs.csv"
    if not f.exists():
        continue
    r = pd.read_csv(f)
    r = r[r.algo == "SA"]
    rows.append({"version": v, "late %": round(r.late_rate.mean() * 100, 1),
                 "extra wait (min/trip)": round(r.early_min_per_trip.mean(), 1), "bus rounds": round(r.B.mean(), 1),
                 "km / day": round(r.km.mean()) if "km" in r else None, "buses used": round(r.buses.mean(), 1)})
rows.append({"version": "old timetable", "late %": round(old_late.mean() * 100, 1),
             "extra wait (min/trip)": round(old_E.mean() / N, 1), "bus rounds": B_old, "km / day": 1130, "buses used": None})
pd.DataFrame(rows).set_index("version")
''')


M("""
### 13.6 โค้ดที่รันจาก terminal (เพื่อให้อ่านได้ครบทุกขั้น)

สองส่วนนี้ไม่รันใน notebook เพราะ:
- **การทดลอง** (`scripts/run_experiment.py`) ใช้ 9 process พร้อมกัน ใช้เวลาประมาณ 50 นาที ถ้ารันใน notebook ทีละครั้งจะใช้ประมาณ 7–8 ชั่วโมง
- **ไฟล์ PDF/HTML/Excel** (`scripts/export_timetable.py`) ต้องเลือกแบบ (A–D) ก่อนโหลดโค้ด จึงเรียกเป็นสคริปต์ในขั้นที่ 13.3

เซลล์ด้านล่างแค่นิยามฟังก์ชันให้อ่าน (ไม่ได้เรียกใช้):

```bash
UNIFLOW_ROUTING_ONLY=1 python3 scripts/run_experiment.py 2000 10              # แบบ D -> results/experiment_depot_routing_only/
python3 scripts/stats.py results/experiment_depot_routing_only                 # สถิติ
python3 scripts/export_timetable.py results/experiment_depot_routing_only all  # ตาราง PDF/HTML/Excel ทุกอัลกอริทึม
```
""")
K("import json, os, time\nfrom concurrent.futures import ProcessPoolExecutor\n\n"
  + src("run_experiment.py", names=["ALGOS", "one_run", "main"]).replace("def main(", "def run_experiment_main(", 1))
K(src("export_timetable.py", names=["COLORS", "KIND_CLASS", "CHROME", "SHORT", "short_name", "name_of", "load",
                                     "routes_info", "route_svg", "html_route", "html_duties", "CSS", "write_html",
                                     "write_xlsx", "export"]).replace("def load(", "def load_export(", 1)
  .replace("sol, top = load(folder, algo)", "sol, top = load_export(folder, algo)", 1)
  + "\n\nprint('▶ ขั้นที่ 13.6: นิยามฟังก์ชันรันการทดลองและทำไฟล์ตารางแล้ว (ไม่ได้เรียกใช้)')")

nb = nbf.v4.new_notebook(cells=C, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
nbf.write(nb, "/Users/rattasatonnomdee/Desktop/Uniflow_EV_Final/notebooks/uniflow_ev.ipynb")
print(len(C), "cells")
