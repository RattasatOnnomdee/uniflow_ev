# Builds notebooks/uniflow_ev.ipynb (code cells pull the code from scripts/ with src()). Run: python3 notebooks/make_notebook.py
import nbformat as nbf
from nbformat.v4 import new_markdown_cell as md, new_code_cell as code

import ast as _ast

from function_notes import NOTES       # Thai one-line description of every function (shown above its cell)

C = []
MISSING = []                           # functions without a description (printed at the end)


def M(s): C.append(md(s.strip("\n")))


def _chunks(text):
    """Split code into pieces: every top-level def/class on its own, the other statements kept together in order.
    Comment lines right above a def go with that def."""
    try:
        body = _ast.parse(text).body
    except SyntaxError:
        return [("code", None, text)]
    lines = text.split("\n")
    starts = []
    for n in body:
        first = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])]) - 1
        while first > 0 and lines[first - 1].lstrip().startswith("#"):
            first -= 1
        starts.append(first)
    out = []
    for i, n in enumerate(body):
        piece = "\n".join(lines[starts[i]:starts[i + 1] if i + 1 < len(body) else len(lines)])
        if isinstance(n, (_ast.FunctionDef, _ast.ClassDef)):
            out.append(("def", n.name, piece))
        elif out and out[-1][0] == "code":
            out[-1] = ("code", None, out[-1][2] + "\n" + piece)
        else:
            out.append(("code", None, piece))
    if starts and starts[0] > 0:                                  # comments / blank lines before the first statement
        head = "\n".join(lines[:starts[0]])
        if head.strip():
            out[0] = (out[0][0], out[0][1], head + "\n" + out[0][2])
    return out


def K(s):
    """Code cell(s). Each top-level function or class gets its own cell with a short Thai note above it,
    so the notebook can be read one function at a time."""
    pieces = _chunks(s.strip("\n"))
    if sum(k == "def" for k, _, _ in pieces) == 0:
        C.append(code(s.strip("\n")))
        return
    for kind, name, piece in pieces:
        piece = piece.strip("\n")
        if not piece.strip():
            continue
        if kind == "def":
            note = NOTES.get(name)
            if note is None:
                MISSING.append(name)
            what = "คลาส" if piece.lstrip().startswith(("class", "@")) and "class " + name in piece else "ฟังก์ชัน"
            C.append(md(f"#### {what} `{name}`" + (f"\n\n{note}" if note else "")))
        C.append(code(piece))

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
            first = tg.elts[0] if isinstance(tg, _ast.Tuple) else tg
            name = first.id if isinstance(first, _ast.Name) else None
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
# Uniflow EV: ลำดับการทำงานทั้งหมด (พร้อมโค้ด)

notebook นี้มีโค้ดของทุกขั้นตอนอยู่ในตัว รันจากบนลงล่างจะได้ผลเหมือนสคริปต์ทุกอย่าง
แต่ละขั้นจะพิมพ์ `▶ ขั้นที่ …` บอกว่ากำลังทำอะไรอยู่

**Notebook กับ scripts:**

| ต้องการ | ใช้ |
|---|---|
| อ่านทำความเข้าใจระบบและโค้ดทั้งหมด | **notebook นี้อย่างเดียวพอ** ไม่ต้องเปิดโฟลเดอร์ `scripts/` เพราะโค้ดเหมือนกันทุกบรรทัด |
| รันการทดลองจริง | `scripts/` ตามคำสั่งในขั้นที่ 16 (รันหลาย process พร้อมกันได้ เร็วกว่ารันใน notebook หลายเท่า) |
| แก้โค้ด | แก้ที่ `scripts/` (ต้นฉบับ) แล้วรัน `python3 notebooks/make_notebook.py` ห้ามแก้โค้ดใน notebook ตรง ๆ เพราะจะถูกเขียนทับ |

**วิธีอ่าน:** ทุกฟังก์ชันและคลาสอยู่ในเซลล์ของตัวเอง เหนือเซลล์มีหัวข้อ `ฟังก์ชัน ชื่อ` และคำอธิบายภาษาไทย 1 บรรทัด
(ทำอะไร → ได้อะไรออกมา) ค่าคงที่และโค้ดที่เรียกใช้ฟังก์ชันอยู่ในเซลล์แยกต่างหาก คำอธิบายทั้งหมดเก็บไว้ใน `notebooks/function_notes.py`

- โค้ดชุดเดียวกันเก็บไว้ใน `scripts/build_data.py` (ขั้นที่ 1–5), `scripts/old_timetable.py` (ขั้นที่ 7–8) และ `scripts/model.py`, `solution.py`, `simulate.py`, `test_simulate.py` (ขั้นที่ 10), `moves.py`, `algorithms.py` (ขั้นที่ 11), `stats.py`, `timetable.py`, `run_experiment.py`, `export_timetable.py` (ขั้นที่ 12), `weight_sweep_analysis.py` (ขั้นที่ 13), `pop_sensitivity.py` (ขั้นที่ 14), `param_sensitivity.py` (ขั้นที่ 15) สำหรับรันจาก terminal
  **ถ้าแก้โค้ดที่ใดที่หนึ่ง ต้องแก้อีกที่ให้ตรงกันด้วย**
- นิยามปัญหาและที่มาของแต่ละส่วนอยู่ใน `docs/problem_definition.md` สมการทางคณิตศาสตร์ (เซต, ตัวแปร, objective, constraint C1–C12, seed, พารามิเตอร์) อยู่ใน `docs/mathematical_model.md`
- ขั้นที่ใช้เวลานาน (การทดลอง 12–15) ใน notebook จะนิยามฟังก์ชันให้อ่าน แล้ววิเคราะห์จากผลที่รันไว้แล้วใน `results/` คำสั่งรันอยู่ในขั้นที่ 16

| ขั้น | ทำอะไร | ผลลัพธ์ |
|---|---|---|
| 0 | ตั้งค่า: path และค่าคงที่ | — |
| 1 | อ่านตารางเรียนทุกสาขา แล้วรวมเป็นตารางเดียว | ตารางคาบเรียนดิบ |
| 2 | ให้แต่ละคาบมี subject_id และหาคาบแรกของแต่ละวัน | `data/clean/schedule.csv` |
| 3 | สร้างนักศึกษา 1,124 คน | `data/clean/students.csv` |
| 4 | สร้าง 15 จุด (รวมจุดพักรถศูนย์ประชุม) ผูกกับป้ายรถจริง และตารางระยะทางตามถนนจริง | `data/clean/points.csv`, `stop_mapping.csv`, `road_distance_km.csv` |
| 5 | ตรวจผล และดูความต้องการเดินทาง | N, B_min |
| 6 | แผนที่ 15 จุดบนถนนจริง, ตรวจระยะถนนเทียบเส้นตรง, ตัวอย่าง LC2/LC3 | แผนที่, ตาราง |
| 7 | นับรอบรถของตารางเก่า | B_old |
| 8 | จำลองคนสายของตารางเก่า | สัดส่วนคนสาย |
| 9 | คำนวณ Z ของตารางเก่า | Z_old |
| 10 | ระบบใหม่: ค่าคงที่, รูปแบบ solution, ตัวจำลอง, ทดสอบ, สุ่ม 1,000 ชุด | Z ของ random baseline |
| 11 | อัลกอริทึม SA, GA, PSO, ACO และลองรันสั้น ๆ | ทุกตัวทำงานได้ |
| **12** | **แบบ D (ผลหลัก): routing อย่างเดียว ตารางล็อกทุก 10 นาที Z = คนสาย + ระยะทาง**: ผล, สถิติ, ตารางเดินรถ, แผนที่บนถนนจริง, โค้ดที่รันจาก terminal | **ผลหลัก** |
| 13 | Fitness function: สูตร หน่วย อัตราแลกเปลี่ยนของ λ และผลการกวาด λ | ตาราง, Pareto front |
| 14 | ความไวต่อขนาดประชากร (POP 20 / 30 / 50) | ผลของ POP, อันดับทุก POP |
| 15 | ความไวต่อพารามิเตอร์ของแต่ละอัลกอริทึม (ทีละตัว ต่ำ / ฐาน / สูง) | ผลของพารามิเตอร์, อันดับเมื่อทุกตัวใช้ค่าดีที่สุด |
| 16 | ลำดับการรันทั้งหมดจาก terminal และแผนที่ สคริปต์ ↔ ขั้น | คำสั่งครบชุด |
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
SPEED = 20.0                  # km/h average on campus
DWELL_S = (50, 70)            # seconds stopped at each stop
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
5. **ป้ายขึ้นรถ:** ดูจาก `data/stops/dorm_stop.csv`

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

    stop_of = pd.read_csv(ROOT / "data" / "stops" / "dorm_stop.csv").set_index("dorm")["home_stop"]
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
## ขั้นที่ 4: 15 จุด ป้ายรถจริง และตารางระยะทางตามถนน

- **ป้ายหอ 5 ป้าย:** พิกัดจาก `stops.csv` (ทีมปักเอง)
- **จุดพักรถ 1 จุด:** ศูนย์ประชุม (`Convention` ใน `stops.csv`) รถทุกคันออกจากที่นี่และกลับมาจอดที่นี่ (C9, ทีมกำหนด)
- **ตึกเรียน 9 ตึก:** ใช้จุดกึ่งกลางของรูปตึกในแผนที่ OpenStreetMap ยกเว้น LI ที่ไม่มีในแผนที่ จึงใช้พิกัดป้าย Social แทน
- **ป้ายรถของตึก:** รถจอดที่ป้ายจริงใน `stops.csv` ไม่ใช่กลางตึก (LC2 และ LC5 ไม่มีป้ายที่ทีมปักไว้ จึงใช้จุดที่ใกล้ที่สุดบนถนนซอยหลังตึกจาก OpenStreetMap: LC2 ห่างกลางตึกประมาณ 35 ม., LC5 ประมาณ 72 ม. ยังต้องยืนยันว่ารถจอดได้จริง)
- **ระยะทาง:** ระยะตามโครงข่ายถนนจริง (OpenStreetMap, ข้อ 4.3) ระยะเส้นตรง (haversine) เก็บไว้เทียบเท่านั้น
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

# the bus stop of each building (stops.csv); LC2 and LC5: nearest point of the OSM service road behind them (verified=no)
BUILDING_STOP = {
    "LC1": "Lecture", "LC2": "LC2", "LC3": "LC3", "LC4": "LC4", "LC5": "LC5",
    "SC": "SC1", "SC3": "SC2_SC3", "LI": "Social", "EGR": "Engineering",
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
    """Straight-line distance in km between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


print("▶ ขั้นที่ 4: สร้าง 15 จุดและตารางระยะทางเส้นตรง (ไว้เทียบ) ...")
points = build_points()
points.to_csv(OUT / "points.csv", index=False)
ll = list(zip(points["lat"], points["lon"]))
dist = pd.DataFrame([[round(haversine_km(a, b), 4) for b in ll] for a in ll],
                    index=points["point_id"], columns=points["point_id"])
dist.to_csv(OUT / "distance_km.csv")
print(f"   {len(points)} จุด -> data/clean/points.csv, distance_km.csv")
points
''')
M("ระยะเส้นตรงระหว่างกลางตึก (กม.) ใช้เทียบเท่านั้น:")
K("dist.round(2)")
M("""
### 4.3 ระยะทางตามโครงข่ายถนนจริง

ใช้แผนที่ถนนสำหรับรถ (`data/map/tu_rangsit_drive.graphml` จาก OpenStreetMap ผ่าน OSMnx ไม่มีทางเดินเท้าหรือทางจักรยาน)
ตัดถนนที่ access = private/no และทางด่วนออก แล้วผูกป้ายแต่ละป้ายกับ **ถนนฝั่งที่รถวิ่งผ่าน**

- ประเทศไทยขับชิดซ้าย ป้ายที่อยู่ทางซ้ายของทิศ u → v จึงใช้โดยรถที่วิ่ง u → v
  ป้ายสองฝั่งถนนจึงอยู่คนละทิศ รถต้องไปกลับรถที่ทางแยกจริง ไม่ข้ามถนนตรง ๆ
- ป้ายต้องห่างถนนไม่เกิน 30 ม. และถ้า `stops.csv` ระบุชื่อถนน จะผูกกับถนนชื่อนั้นเท่านั้น
- ระยะ a → b = ส่วนที่เหลือของถนนช่วงของ a + ทางสั้นสุดตามถนน (ความยาวจริงของถนนแต่ละช่วง) + ระยะถึง b
- **D[a][b] ไม่จำเป็นต้องเท่ากับ D[b][a]** (ถนนทางเดียว และป้ายอยู่คนละฝั่ง) ไม่มีทาง = inf (ไม่ใช่ 0)

โค้ดชุดเดียวกับ `scripts/road_network.py`
""")
K("""import math
from dataclasses import dataclass
from functools import lru_cache

import networkx as nx
import osmnx as ox
from pyproj import Transformer
from shapely.geometry import LineString, Point

CLEAN = OUT

""" + src("road_network.py") + '''


print("▶ ขั้นที่ 4.3: ผูกป้ายกับถนน และหาระยะทางตามถนน ...")
rn = net()
print(f"   ถนน {len(rn.G)} จุดเชื่อม, {rn.G.number_of_edges()} ช่วงทาง (ตัดออก {rn.removed})")
mapping, road_km = build(points)
print(f"   -> data/clean/stop_mapping.csv, road_distance_km.csv; ไม่มีทาง {int(np.isinf(road_km.to_numpy()).sum())} คู่")
mapping[["point_id", "stop_id", "road", "side", "snap_m", "oneway"]]
''')
M("ระยะทางตามถนน (กม.) แถว = จาก, คอลัมน์ = ถึง:")
K("road_km.round(2)")
M("เวลาวิ่งระหว่างจุด (นาที) = ระยะถนน ÷ 20 กม./ชม. × 60:")
K("(road_km / SPEED * 60).round(1)")
M("""
### 4.4 ฟังก์ชันวาดถนนจริง (ใช้ในแผนที่ทุกขั้นต่อจากนี้)

- `draw_roads` วาดถนนที่รถวิ่งได้ทั้งหมด (สีเทา)
- `leg_xy(a, b)` คืนเส้นทางที่รถวิ่งจริงจากป้าย a ไปป้าย b ตามกติกาเดียวกับระยะในข้อ 4.3
  (เริ่มจากจุดที่ป้ายอยู่บนถนน วิ่งตามทางสั้นสุด แล้วหยุดที่ป้าย b ฝั่งที่รถวิ่ง)
- ใช้การแปลงพิกัดเดียวกับ `x_m`, `y_m` ใน `points.csv`
""")
K('''
from shapely.ops import substring

lat0, lon0 = points["lat"].mean(), points["lon"].mean()     # same flat projection as x_m, y_m in points.csv
snaps = point_snaps(points)                                 # point id -> where its bus stop sits on the road


def to_xy(lat, lon):
    return (lon - lon0) * 111_320 * math.cos(math.radians(lat0)), (lat - lat0) * 110_574


def line_xy(g):
    return [to_xy(la, lo) for lo, la in g.coords]


def leg_xy(a, b):
    """x/y of the road driven from snap a to snap b (RoadNet.leg_lonlat, same rule as RoadNet.dist_m)."""
    return [to_xy(la, lo) for lo, la in rn.leg_lonlat(a, b)]


def draw_roads(ax, alpha=0.6):
    seen = set()
    for u, v, k in rn.G.edges(keys=True):
        if (v, u) in seen:
            continue
        seen.add((u, v))
        xs, ys = zip(*line_xy(rn.edge_geom(u, v, k)))
        ax.plot(xs, ys, color="#ced4da", lw=0.9, alpha=alpha, zorder=0)


def zoom(ax, pad=150):
    x, y = points["x_m"], points["y_m"]
    ax.set_xlim(x.min() - pad, x.max() + pad); ax.set_ylim(y.min() - pad, y.max() + pad)
    ax.set_aspect("equal")


print("▶ ขั้นที่ 4.4: ฟังก์ชันวาดถนนพร้อมใช้")
''')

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
## ขั้นที่ 6: แผนที่ 15 จุดบนถนนจริง

- เส้นสีเทา = ถนนที่รถวิ่งได้ (OpenStreetMap)
- **วงกลม = ป้ายรถจริง** ที่รถจอด: สีฟ้า = ป้ายหอ, สีส้ม = ป้ายของตึกเรียน, สี่เหลี่ยมสีเทา = จุดพักรถศูนย์ประชุม
- กากบาทสีส้ม = กลางตึกเรียน เส้นประ = เดินจากป้ายไปตึก
- ลูกศรเล็กที่ป้าย = ทิศที่รถวิ่งผ่านป้ายนั้น (ขับชิดซ้าย ป้ายอยู่ซ้ายมือของรถ)
""")
K('''
print("▶ ขั้นที่ 6: วาดแผนที่บนถนนจริง ...")
P = points.set_index("point_id")
fig, ax = plt.subplots(figsize=(15, 11))
draw_roads(ax)
face = {"dorm": "#4dabf7", "building": "#ff922b", "depot": "#868e96"}
labels = {}
for p, r in P.iterrows():
    labels.setdefault(r.stop_id, []).append(p)
for p, r in P.iterrows():
    sx, sy = to_xy(r.stop_lat, r.stop_lon)
    if r.type == "building":                                   # building centre and the walk to its stop
        bx, by = to_xy(r.lat, r.lon)
        ax.plot([sx, bx], [sy, by], ls="--", color=face["building"], lw=1, zorder=2)
        ax.scatter(bx, by, marker="x", s=60, c=face["building"], zorder=3)
    s = snaps[p]                                               # travel direction at the stop
    g = rn.edge_geom(s.u, s.v, s.key)
    f = s.offset_m / s.length_m if s.length_m else 0
    seg = line_xy(substring(g, max(0, f - 0.15), min(1, f + 0.15), normalized=True))
    (x1, y1), (x2, y2) = seg[0], seg[-1]
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="->", color="black", lw=1.2), zorder=4)
    ax.scatter(sx, sy, s=150, c=face[r.type], marker="s" if r.type == "depot" else "o", edgecolors="black",
               zorder=5)
for stop, ps in labels.items():
    r = P.loc[ps[0]]
    sx, sy = to_xy(r.stop_lat, r.stop_lon)
    ax.annotate(" / ".join(ps), (sx, sy), xytext=(8, 8), textcoords="offset points", fontsize=10, weight="bold",
                zorder=6, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
zoom(ax); ax.axis("off")
ax.set_title("15 points on the road network: bus stops (circles), building centres (x), walk (dashed)")
print(f"   ป้ายรถ {len(labels)} ป้าย สำหรับ {len(P)} จุด (ทุกจุดมีป้ายของตัวเอง)")
''')

M("""
### 6.1 ตรวจระยะทางตามถนน เทียบกับระยะเส้นตรง

ระยะเส้นตรงระหว่างป้าย (haversine) เทียบกับระยะที่รถวิ่งจริง ทุกคู่ทั้งสองทิศ
คู่ที่ระยะถนนยาวกว่าเส้นตรงมาก คือคู่ที่รถต้องอ้อมไปกลับรถ หรือป้ายอยู่ฝั่งตรงข้ามกับทิศที่รถมา
""")
K('''
rows = []
for a in P.index:
    for b in P.index:
        if a == b:
            continue
        h = haversine_km((P.at[a, "stop_lat"], P.at[a, "stop_lon"]), (P.at[b, "stop_lat"], P.at[b, "stop_lon"]))
        rows.append(dict(From=a, To=b, haversine_km=round(h, 3), road_km=road_km.at[a, b],
                         diff_pct=round((road_km.at[a, b] - h) / h * 100, 1) if h > 0 else None))
cmp_tab = pd.DataFrame(rows)
ok = cmp_tab[cmp_tab.haversine_km > 0]
ratio = ok.road_km / ok.haversine_km
asym = sum(abs(road_km.iat[i, j] - road_km.iat[j, i]) > 0.01 for i in range(len(P)) for j in range(i + 1, len(P)))
print(f"▶ ขั้นที่ 6.1: {len(cmp_tab)} คู่ ระยะถนน/เส้นตรง: มัธยฐาน {ratio.median():.2f} เท่า "
      f"(ต่ำสุด {ratio.min():.2f}, สูงสุด {ratio.max():.2f}); คู่ที่ไปกับกลับยาวไม่เท่ากัน {asym} จาก "
      f"{len(P) * (len(P) - 1) // 2} คู่")
print("   10 คู่ที่ต้องอ้อมมากที่สุด:")
ok.assign(ratio=ratio.round(2)).nlargest(10, "ratio")
''')

M("""
### 6.2 ตัวอย่าง LC2 / LC3: ป้ายสองฝั่งถนน

- LC2 มีป้ายแยกบนถนนซอยหลังตึก (ฝั่งเหนือ) ไม่ได้อยู่บนถนนปรีดี พนมยงค์เหมือน LC3
- ป้าย LC3 กับป้ายฝั่งตรงข้าม (LC3_Opp) ห่างกันประมาณ 30 ม. เป็นเส้นตรง
  แต่รถต้องวิ่งไปกลับรถที่ทางแยก ระยะจริงจึงยาวกว่ามาก และไปกับกลับไม่เท่ากัน
""")
K('''
stops_raw = stop_table()
side = {k: rn.snap_stop(k, stops_raw.at[k, "lat"], stops_raw.at[k, "lon"], stops_raw.at[k, "road"])
        for k in ("LC3", "LC3_Opp")}
fig, axes = plt.subplots(1, 2, figsize=(16, 6))
for ax, (a, b), c in zip(axes, (("LC3", "LC3_Opp"), ("LC3_Opp", "LC3")), ("#d9480f", "#1f6fb2")):
    draw_roads(ax, alpha=1)
    xs, ys = zip(*leg_xy(side[a], side[b]))
    ax.plot(xs, ys, color=c, lw=3, zorder=3)
    ax.annotate("", (xs[-1], ys[-1]), (xs[-2], ys[-2]), arrowprops=dict(arrowstyle="->", color=c, lw=3), zorder=4)
    for k in side:
        x, y = to_xy(stops_raw.at[k, "lat"], stops_raw.at[k, "lon"])
        ax.scatter(x, y, s=140, c="#ff922b" if k == "LC3" else "white", edgecolors="black", zorder=5)
        ax.annotate(k, (x, y), xytext=(6, 6), textcoords="offset points", weight="bold", zorder=6)
    for bname in ("LC2", "LC3"):
        x, y = to_xy(P.at[bname, "lat"], P.at[bname, "lon"])
        ax.scatter(x, y, marker="x", s=80, c="#ff922b", zorder=5)
        ax.annotate(f"{bname} building", (x, y), xytext=(6, -12), textcoords="offset points", fontsize=8)
    d = rn.dist_m(side[a], side[b])
    cx, cy = to_xy(stops_raw.at["LC3", "lat"], stops_raw.at["LC3", "lon"])
    ax.set_xlim(cx - 320, cx + 320); ax.set_ylim(cy - 180, cy + 260); ax.set_aspect("equal")
    h = haversine_km(*[(stops_raw.at[k, "lat"], stops_raw.at[k, "lon"]) for k in (a, b)])
    ax.set_title(f"{a} -> {b}: straight {h * 1000:.0f} m, road {d:.0f} m")
    print(f"   {a} -> {b}: เส้นตรง {h * 1000:.0f} ม., ตามถนน {d:.0f} ม. ผ่าน {' > '.join(rn.path_roads(rn.path(side[a], side[b])))}")
plt.tight_layout()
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

ใช้กฎเดียวกับระบบใหม่: ระยะตามโครงข่ายถนน 20 กม./ชม. จอดป้ายละ 50–70 วินาที รถจุ 35 คน และเลือกรอบที่ถึงตึก 5–10 นาทีก่อนเรียน (ถ้าไม่มีใช้รอบสำรอง)

ข้อตกลงเพิ่มเติมสำหรับระบบเก่า:
- ส่งรถ 1 คันต่อรอบ
- ความถี่สุ่มในช่วงบนป้าย
- ป้ายเก่าไม่ได้อยู่ที่ตึก นักศึกษาจึงเดิน (5 กม./ชม.) ไปป้ายที่อยู่ในรัศมี 500 ม.

### 8.1 แปลงสายรถเก่าเป็นลำดับป้าย พร้อมระยะสะสม

สายที่ "วนกลับเส้นทางเดิม" จะวิ่ง START → END แล้วย้อนกลับมาทางเดิม
""")
K('''
WALK, WALK_MAX_KM = 5.0, 0.5


''' + src("old_timetable.py", names=["build_routes"]).replace("road_network.net()", "net()") + '''


old_routes, stop_coord = build_routes()
for r in old_routes:
    print(f"สาย {r['name']}: {len(r['pos'])} ป้าย, 1 วง {r['loop_km']:.2f} กม. (ตามถนน)")
''')
M("""
### 8.1.1 แผนที่สายรถเก่าแบบกราฟ

วาดป้ายของสายรถเก่าทั้ง 5 สายเป็นกราฟแบบเดียวกับขั้นที่ 6

- วงกลมเล็ก = ป้ายรถเก่า (ชื่อป้ายตาม `stops.csv`)
- เส้นสี = ถนนที่รถแต่ละสายวิ่งจริง (ทางสั้นสุดระหว่างป้ายตามลำดับบนป้ายสายรถ) เลื่อนเส้นเล็กน้อยให้เห็นสายที่วิ่งทับกัน
- ★ = ต้นสาย

ภาพนี้ช่วยให้เห็นว่าระบบเก่าวิ่งผ่านจุดไหนบ้าง ภาพเล็กด้านล่างแยกให้ดูทีละสาย เทียบกับ 15 จุดของเรา
""")
K('''
lat0, lon0 = points["lat"].mean(), points["lon"].mean()     # same projection as points.csv


def to_xy(lat, lon):
    return (lon - lon0) * 111_320 * math.cos(math.radians(lat0)), (lat - lat0) * 110_574


def route_road_xy(snap_list, close=True):
    """x/y of a whole route driven on the roads through the given snaps (back to the start if close)."""
    seq = list(snap_list) + ([snap_list[0]] if close else [])
    pts = []
    for a, b in zip(seq, seq[1:]):
        pts += leg_xy(a, b)
    return pts


old_stops = sorted({s for r in old_routes for s, _, _ in r["pos"]})
sxy = {s: to_xy(*stop_coord[s]) for s in old_stops}

fig, ax = plt.subplots(figsize=(16, 13))
draw_roads(ax)
for k, r in enumerate(old_routes):
    xs, ys = zip(*route_road_xy(r["snaps"]))
    off = (k - 2) * 6                                       # small shift so overlapping routes stay visible
    ax.plot(np.array(xs) + off, np.array(ys) + off, color=ROUTES["routes"][k]["color"], lw=2.2, alpha=0.85,
            zorder=2, label=f"route {r['name']}: {r['loop_km']:.2f} km per loop")
for s, (x, y) in sxy.items():
    ax.scatter(x, y, s=70, c="white", edgecolors="black", linewidths=1, zorder=3)
    ax.annotate(s, (x, y), xytext=(6, 6), textcoords="offset points", fontsize=7, zorder=4,
                bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.8))
for k, r in enumerate(old_routes):
    x, y = sxy[r["pos"][0][0]]
    ax.scatter(x, y, s=400, marker="*", c=ROUTES["routes"][k]["color"], edgecolors="black", zorder=5)
ax.legend(loc="lower left"); ax.set_aspect("equal"); ax.axis("off")
ax.set_title(f"old timetable on the road network: {len(old_stops)} stops (★ = start of route)")
''')
K('''
def draw_base(ax):
    draw_roads(ax, alpha=0.5)
    for typ, c in (("dorm", "tab:blue"), ("building", "tab:orange"), ("depot", "dimgray")):
        p = points[points["type"] == typ]
        xs, ys = zip(*[to_xy(a, b) for a, b in zip(p["stop_lat"], p["stop_lon"])])
        ax.scatter(xs, ys, s=70, c=c, marker="s" if typ == "depot" else "o", alpha=0.45, zorder=2)
        for pid, x, y in zip(p["point_id"], xs, ys):
            ax.annotate(pid, (x, y), xytext=(4, 4), textcoords="offset points", fontsize=7, alpha=0.7)
    zoom(ax)


def draw_route(ax, k, lw=2.0):
    r, color = old_routes[k], ROUTES["routes"][k]["color"]
    xs, ys = zip(*route_road_xy(r["snaps"]))
    ax.plot(xs, ys, "-", color=color, lw=lw, alpha=0.85, zorder=3)
    sx, sy = zip(*[sxy[s] for s, _, _ in r["pos"]])
    ax.scatter(sx, sy, s=12, c="black", zorder=4)
    ax.scatter(sx[:1], sy[:1], s=180, marker="*", c=color, edgecolors="black", zorder=5)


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

    Z = λ1 · L / N + λ2 · (1 − D_min / D)          ทั้งสองพจน์ไม่มีหน่วย อยู่ในช่วง 0–1 และ minimize ทั้งคู่

- L / N = สัดส่วนเที่ยวที่สาย, D = กิโลเมตรถนนที่รถวิ่งรวมต่อวัน
- D_min = 1,062.72 กม./วัน = 54 รอบ × 5 สาย × วงที่สั้นที่สุดที่มีได้ (ศูนย์ประชุม → Green → LC1 → กลับ = 3.936 กม.)
  เป็นขอบล่างที่คำนวณจากข้อมูลก่อนค้นหา (`model.d_min` ในขั้นที่ 10)
- ตารางเก่า D = D_old = 1,485.2 กม./วัน (204 รอบ × ความยาว 1 วงของแต่ละสาย ตามโครงข่ายถนนเดียวกัน)
- น้ำหนัก λ1 = λ2 = 0.5 (ยืนยันด้วยการกวาด λ ในขั้นที่ 13) สมการทั้งหมดอยู่ใน `docs/mathematical_model.md`
- การถึงก่อนเกิน 10 นาที (C8) ไม่อยู่ใน Z แต่รายงานแยก
""")
K('''
print("▶ ขั้นที่ 9: คำนวณ Z ของตารางเก่า")
lam1, lam2 = 0.5, 0.5
D_MIN_KM, D_OLD_KM = 1062.72, 1485.2   # model.D_MIN and model.D_OLD (loaded in step 10)
f_late = old_late.mean()                # share of trips that are late
f_D = 1 - D_MIN_KM / D_OLD_KM            # the old timetable drives D_old km per day
Z_old = lam1 * f_late + lam2 * f_D
print(f"   N = {N}, B_old = {B_old} รอบ/วัน")
print(f"   Z_old = {lam1} x {f_late:.3f} + {lam2} x (1 - {D_MIN_KM}/{D_OLD_KM}) = {lam1} x {f_late:.3f} + {lam2} x {f_D:.3f} = {Z_old:.3f}")
''')



M("""
## ขั้นที่ 10: ระบบใหม่ — ตัวจำลองและรูปแบบ solution

ส่วนนี้คือหัวใจของโปรเจกต์ ทุกอัลกอริทึม (GA, PSO, SA, ACO) จะใช้โค้ดชุดนี้ร่วมกัน

- **solution** = 5 สาย แต่ละสายคือลำดับจุด (หอก่อน แล้วค่อยตึก) **อัลกอริทึมเลือกแค่ส่วนนี้**
- ล็อกเหมือนกันทุกคำตอบ: ทุกสายออกจากจุดพักรถศูนย์ประชุมทุก 10 นาที 07:30–16:20, สายละ 6 คัน,
  ปกติรอบละ 1 คัน รอบที่คนเยอะปล่อยรถว่างของสายนั้นเพิ่ม, รถเต็มต้องรอคันหลัง
- รถวิ่งเปล่าจากศูนย์ประชุมไปหอแรก และวิ่งเปล่ากลับมาจอดที่ศูนย์ประชุมทุกรอบ (C9)
- **ตัวจำลอง** รับ solution แล้วคืนค่า L (คนสาย), E (รอเกิน), B (คัน-รอบต่อวัน), D (กม. ต่อวัน) และ Z

โค้ดชุดเดียวกันอยู่ใน `scripts/model.py`, `scripts/solution.py`, `scripts/simulate.py` และ `scripts/test_simulate.py`
(เซลล์ด้านล่างดึงโค้ดมาจากไฟล์เหล่านี้ตอนสร้าง notebook จึงตรงกันทุกบรรทัด)

### 10.1 ค่าคงที่ของปัญหา และข้อมูลที่ตัวจำลองใช้

`Data` เก็บทุกอย่างที่ต้องใช้ซ้ำ ได้แก่ รหัสจุด, ตารางระยะทาง และการเดินทางไปคาบแรกของแต่ละวัน
""")
K("import os\nfrom dataclasses import dataclass, field\n\n" + src("model.py") + '''


print("▶ ขั้นที่ 10.1: โหลดข้อมูลของระบบใหม่ ...")
data = load_data()
print(f"   {len(data.dorms)} ป้ายหอ, {len(data.blds)} ตึก, N = {data.N}, D_min = {D_MIN} กม. ต่อวัน (คำนวณใหม่ {d_min(data):.2f}), {len(DEPS)} รอบต่อสาย")
''')

M("""
### 10.2 รูปแบบ solution

```
solution = [ สาย1, สาย2, สาย3, สาย4, สาย5 ]
สาย r   = { "dorms": ["Dorm", "Dorm_C2"],          ← ป้ายหอตามลำดับ        (อัลกอริทึมเลือก)
            "blds":  ["LC5", "LC4", "SC3"],        ← ตึกตามลำดับ          (อัลกอริทึมเลือก)
            "deps":  [450, 460, …, 980] }          ← ทุก 10 นาที 07:30–16:20 (ล็อก ไม่ได้เลือก)
```

ฟังก์ชันที่ทุกอัลกอริทึมใช้ร่วมกัน:

| ฟังก์ชัน | ทำอะไร |
|---|---|
| `problems(sol)` / `is_valid(sol)` | ตรวจ C1–C4 แล้วบอกว่าผิดข้อไหน |
| `repair(sol)` | ซ่อมให้ถูกเงื่อนไข: 5 สาย, เวลาออกตามตาราง, จุดที่ไม่มีสายผ่านถูกแทรกในตำแหน่งที่เพิ่มระยะน้อยที่สุด |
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

1. **เวลาวิ่ง:** แต่ละสาย เวลาถึงแต่ละจุด = ระยะถนนสะสม ÷ 20 กม./ชม. + เวลาจอด 50–70 วินาทีที่ป้ายก่อนหน้า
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
   - **ถึงก่อนเกิน 10 นาที** (C8) นับจำนวนเที่ยวและนาทีที่รอเกิน รายงานแยก ไม่อยู่ใน Z
5. **ผลลัพธ์:** B = Σ m, D = Σ m × ระยะ 1 วงตามถนน, L = ค่าเฉลี่ยของคนสาย (5 วัน) จากทุก seed และ
   Z = 0.5 · L / N + 0.5 · (1 − D_min / D)   (ทั้งสองพจน์อยู่ในช่วง 0–1)
   ถ้าสายไหนมีช่วงที่ไม่มีถนนไปถึง คำตอบนั้นถูกปฏิเสธ (Z = inf)

ตอนอัลกอริทึมค้นหาใช้ seed 0, 1, 2 เหมือนกันทุก solution จะได้เทียบกันได้ ตอนสรุปผลสุดท้ายใช้ 10 seed

ทุกสายผ่านหอครบก่อนแล้วค่อยไปตึก คนบนรถจึงมากที่สุดตอนออกจากหอสุดท้าย ความจุของรอบหนึ่งจึงเท่ากับ 35 × m
""")
K(src("simulate.py"))

M("""
### 10.4 ทดสอบกับกรณีเล็กที่คิดมือได้

โลกเล็ก ๆ: มีป้ายหอ A กับตึก X ห่างกัน 1.5 กม. ขับ 3 นาที บวกจอดป้าย A อีก 15–20 วินาที
(ข้อทดสอบตั้งความเร็ว 30 กม./ชม. และจอด 15–20 วินาทีชั่วคราว เพื่อให้คิดมือง่าย แล้วคืนค่าจริงตอนจบ)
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
### 11.2 อัลกอริทึม 4 ตัว

| | หลักการ |
|---|---|
| **SA** | ทำ move ทีละครั้ง ถ้าแย่ลงยังรับได้ด้วยความน่าจะเป็น e^(−ΔZ/T) และค่อย ๆ ลด T |
| **GA** | chromosome = solution ทั้งชุด, crossover = ลูกได้สายทั้งสายจากพ่อและแม่, mutation = 1 move |
| **PSO** | particle คัดลอกสายจาก best ของตัวเอง (c1) และ best ของฝูง (c2) แล้วสุ่ม move (w) |
| **ACO** | มดสร้างสายทีละจุดตาม pheromone(i→j)^α × (1/ระยะ)^β |

`Budget` นับจำนวนครั้งที่ประเมิน จำ solution ที่ดีที่สุด และเก็บประวัติไว้วาดกราฟ convergence
""")
K("import copy\n\n" + src("algorithms.py"))

M("""
### 11.3 ลองรันสั้น ๆ (งบ 300 ครั้ง) ให้เห็นว่าทุกตัวทำงาน

การทดลองจริงใช้งบ 2,000 ครั้ง รัน 10 ครั้งต่ออัลกอริทึม ด้วย `python3 scripts/run_experiment.py 2000 10`
(ใช้เวลานาน จึงรันจาก terminal แล้วอ่านผลในขั้นที่ 12 โค้ดที่ใช้รันอยู่ในขั้นที่ 12.5)
""")
K('''
print("▶ ขั้นที่ 11.3: ลองรันทุกอัลกอริทึม งบ 300 ครั้ง ...")
for name, f in ALGORITHMS.items():
    t0 = time.time()
    r = f(data, 300, 0)
    print(f"   {name:4s} Z = {r['Z']:.4f}  ({len(r['history'])} ครั้ง, {time.time() - t0:.0f} วินาที)")
''')

M("""
## ขั้นที่ 12: แบบ D (ผลหลัก) — routing อย่างเดียว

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

    Z = 0.5 · L / N  +  0.5 · (1 − D_min / D)

- D = กิโลเมตรที่รถวิ่งรวมต่อวัน (ทุกคันทุกรอบ ตั้งแต่ออกจนกลับศูนย์ประชุม), D_min = 1,062.72 กม./วัน
- ที่ D ≈ 1,800 กม./วัน: 1 กม./วัน ≈ คนสาย 1.5 เที่ยว
- GA, PSO, ACO ใช้ประชากร 30 เท่ากัน และทุกอัลกอริทึมได้งบ 2,000 คำตอบเท่ากัน

รันด้วย `python3 scripts/run_experiment.py 2000 10` ผลอยู่ใน `results/experiment_depot_routing_only/`
""")
M("""
### 12.0 ฟังก์ชันที่ใช้ในขั้นนี้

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


pages = {}                       # exported pages to preview (filled in 12.3)


def preview(name, height=650):
    """Show an exported page inside a frame, so its own styles do not change the notebook."""
    return HTML(f'<iframe srcdoc="{_html.escape(pages[name])}" style="width:100%;height:{height}px;'
                f'border:1px solid #ccc;border-radius:6px"></iframe>')


pxy = points.set_index("point_id")[["x_m", "y_m"]]
print("▶ ขั้นที่ 12.0: โหลดฟังก์ชันที่ใช้ในขั้นที่ 12 แล้ว (holm, timetable, show_table, preview)")
''')

K('''
print("▶ ขั้นที่ 12.1: ผลแบบ D (งบ 2,000 ครั้ง × 10 การรัน) ...")
RES_D = ROOT / "results" / "experiment_depot_routing_only"
runs_D = pd.read_csv(RES_D / "runs.csv")
gD = runs_D.groupby("algo")
summary_D = pd.DataFrame({"Z": gD.Z.mean(), "Z_sd": gD.Z.std(), "late %": gD.late_rate.mean() * 100,
                          "km per day": gD.km.mean(), "km per round": (gD.km.mean() / gD.B.mean()),
                          "early >10 min %": gD.early_rate.mean() * 100, "extra wait (min/trip)": gD.early_min_per_trip.mean(),
                          "bus rounds": gD.B.mean(), "buses on road": gD.buses.mean()}).sort_values("Z").round(3)
summary_D.loc["old timetable"] = [round(Z_old, 3), None, round(old_late.mean() * 100, 1), D_OLD, round(D_OLD / B_old, 2),
                                  None, round(old_E.mean() / N, 2), B_old, None]
print("   km per round = กม. ที่รถวิ่ง 1 รอบโดยเฉลี่ย (ศูนย์ประชุม → หอ → ตึก → กลับ, ระยะถนน)")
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
ax[2].set_xlabel("road km per day"); ax[2].set_ylabel("late %"); ax[2].set_title("each run: distance vs late"); ax[2].legend()
plt.tight_layout()
''')

M("""
### 12.2 ทดสอบทางสถิติ (แบบ D)

Friedman ทดสอบทุกอัลกอริทึมพร้อมกัน แล้ว Wilcoxon ทีละคู่ปรับด้วย Holm (ใช้ non-parametric เพราะมี 10 การรันและ Z ไม่ได้กระจายแบบปกติ)
""")
K('''
print("▶ ขั้นที่ 12.2: สถิติแบบ D ...")
table_D = runs_D.pivot(index="seed", columns="algo", values="Z")
for label, t in (("SA, GA, PSO, ACO", table_D),):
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
### 12.3 ตารางเดินรถแบบ D

คำตอบที่ดีที่สุดของแต่ละอัลกอริทึม (ตารางเต็มของทุกตัวอยู่ใน `results/experiment_depot_routing_only/timetables/<ALGO>/`)
ด้านล่างแสดงตารางเต็มของคำตอบที่ดีที่สุดรวม: 1 แถว = รถ 1 คันวิ่ง 1 รอบ, รถคันที่ = เลข สาย-คัน

**การจัดคนขับ (ทีมเลือก):** รถ 6 คันของแต่ละสายสลับกันออกตามลำดับ 1 → 2 → … → 6 → 1 (ข้ามคันที่ยังไม่กลับ)
เช่น สาย 2: คัน 2-1 ออก 07:30, 2-2 ออก 07:40, …, 2-6 ออก 08:10 แล้ว 2-1 ออกอีกครั้ง 08:20
แต่ละคันจึงวิ่งประมาณ 9–11 รอบต่อวัน และได้พักที่ศูนย์ประชุมระหว่างรอบ (ช่อง "พักสั้นสุด" ในตารางรถแต่ละคัน)
แลกกับต้องมีคนขับครบ 30 คน ถึงรถที่วิ่งพร้อมกันสูงสุดจะมีประมาณ 21 คัน
""")
K('''
print("▶ ขั้นที่ 12.3: ตารางเดินรถแบบ D ...")
best_all_D = json.load(open(RES_D / "best.json"))
rows = []
for algo, row in (runs_D.sort_values("Z").groupby("algo").head(1).set_index("algo").loc[order_D].iterrows()):
    sol_d = best_all_D[f"{algo}_{int(row.seed)}"]
    r = evaluate(sol_d, data, seeds=SEEDS_FINAL, detail=True)
    rows.append(dict(algo=algo, seed=int(row.seed), Z=round(r["Z"], 3), late=f"{r['late_rate']:.1%}",
                     km_per_round=round(r["D"] / r["B"], 2), bus_rounds=r["B"], buses=r["buses"],
                     buses_per_route=r["buses_per_route"]))
display(pd.DataFrame(rows).set_index("algo"))

key_D = runs_D.sort_values("Z").iloc[0]
top_D = best_all_D[f"{key_D.algo}_{int(key_D.seed)}"]
tables_D, d_D = timetable(top_D, data)
duties_D = bus_duties(top_D, data, assign_buses(top_D, data, d_D)[0])
print(f"   คำตอบที่ดีที่สุดรวม: {key_D.algo} seed {int(key_D.seed)} | Z {d_D['Z']:.3f} | สาย {d_D['late_rate']:.1%} | "
      f"{d_D['B']} คัน-รอบ | หมุนเวียนรถ {len(duties_D)} คัน (วิ่งพร้อมกันสูงสุด {d_D['buses']} คัน)")
for k, t in tables_D.items():
    rt = top_D[k - 1]
    display(Markdown(f"#### สาย {k}: {' → '.join(rt['dorms'])} → {' → '.join(rt['blds'])}  ({len(t)} คัน-รอบ/วัน)"))
    display(show_table(t, ROUTE_COLORS[(k - 1) % len(ROUTE_COLORS)]))
display(Markdown(f"#### รถแต่ละคันวิ่งรอบไหนบ้าง ({len(duties_D)} คัน)"))
display(duties_D.style.set_properties(**{"text-align": "center", "background-color": "#ffffff", "color": "#212529"})
        .set_properties(subset=["จำนวนรอบ"], **{"background-color": "#fff3bf", "color": "#212529", "font-weight": "bold"}))
''')
K('''
print("▶ ขั้นที่ 12.3: สร้างไฟล์ตารางพร้อมใช้ของแบบ D (PDF/HTML/Excel ทุกอัลกอริทึม) ...")
res = subprocess.run([sys.executable, str(ROOT / "scripts" / "export_timetable.py"), str(RES_D), "all"],
                     capture_output=True, text=True, cwd=ROOT / "scripts")
print("  ", sum(line.startswith("saved") for line in res.stdout.splitlines()), "ไฟล์")
pages[RES_D.name] = (RES_D / "timetable_print.html").read_text(encoding="utf-8")
preview(RES_D.name)
''')

M("""
### 12.4 แผนที่เส้นทางแบบ D

- **ซ้าย:** สายรถใหม่ของคำตอบที่ดีที่สุด วาดตามถนนที่รถวิ่งจริง เส้นประ = รถวิ่งเปล่าจากและกลับศูนย์ประชุม (สี่เหลี่ยมสีเทา)
- **ขวา:** สายรถเก่า 5 สาย บนถนนเดียวกัน
""")
K('''
fig, axes = plt.subplots(1, 2, figsize=(20, 8))
ax = axes[0]
draw_base(ax)
for k, r in enumerate(top_D):
    seq = r["dorms"] + r["blds"]
    c = ROUTE_COLORS[k % len(ROUTE_COLORS)]
    off = (k - (len(top_D) - 1) / 2) * 6
    path = [snaps[data.depot]] + [snaps[p] for p in seq] + [snaps[data.depot]]
    for i, (a, b) in enumerate(zip(path, path[1:])):
        xs, ys = zip(*leg_xy(a, b))
        empty = i == 0 or i == len(path) - 2                  # depot -> first dorm, last building -> depot
        ax.plot(np.array(xs) + off, np.array(ys) + off, ls="--" if empty else "-", color=c,
                lw=1.2 if empty else 2.4, alpha=0.55 if empty else 0.9, zorder=3)
    ax.plot([], [], color=c, lw=3,
            label=f"route {k + 1} ({route_loop_km(r, data):.2f} km per round): " + " -> ".join(seq))
ax.legend(loc="lower left", fontsize=8); ax.set_title(f"best routes on the road network ({key_D.algo} seed {int(key_D.seed)})")
draw_base(axes[1])
for k in range(len(old_routes)):
    draw_route(axes[1], k, lw=1.5)
axes[1].set_title("old timetable: 5 routes on the road network")
plt.tight_layout()
''')

M("""
### 12.5 โค้ดที่รันจาก terminal (เพื่อให้อ่านได้ครบทุกขั้น)

สองส่วนนี้ไม่รันใน notebook เพราะ:
- **การทดลอง** (`scripts/run_experiment.py`) ใช้ 9 process พร้อมกัน ใช้เวลาประมาณ 50 นาที ถ้ารันใน notebook ทีละครั้งจะใช้ประมาณ 7–8 ชั่วโมง
- **ไฟล์ PDF/HTML/Excel** (`scripts/export_timetable.py`) ต้องเลือกแบบ (A–D) ก่อนโหลดโค้ด จึงเรียกเป็นสคริปต์ในขั้นที่ 12.3

เซลล์ด้านล่างแค่นิยามฟังก์ชันให้อ่าน (ไม่ได้เรียกใช้):

```bash
python3 scripts/run_experiment.py 2000 10                                     # -> results/experiment_depot_routing_only/
python3 scripts/run_experiment.py 2000 10 0.5                                 # λ1 = 0.5 -> results/weight_sweep/lambda_0.5/
python3 scripts/stats.py results/experiment_depot_routing_only                 # สถิติ
python3 scripts/export_timetable.py results/experiment_depot_routing_only all  # ตาราง PDF/HTML/Excel ทุกอัลกอริทึม
```
""")
K("import json, os, time\nfrom concurrent.futures import ProcessPoolExecutor\n\n"
  + src("run_experiment.py", names=["MAIN_OUT", "SWEEP_OUT", "ALGOS", "one_run", "main"]).replace("def main(", "def run_experiment_main(", 1))
K(src("export_timetable.py", names=["COLORS", "KIND_CLASS", "CHROME", "SHORT", "short_name", "name_of", "load",
                                     "routes_info", "MAP_W", "_MAP", "map_base", "route_svg", "html_route", "html_duties", "CSS", "write_html",
                                     "write_xlsx", "export"]).replace("def load(", "def load_export(", 1)
  .replace("road_network.net()", "net()").replace("road_network.point_snaps(", "point_snaps(")
  .replace("sol, top = load(folder, algo)", "sol, top = load_export(folder, algo)", 1)
  + "\n\nprint('▶ ขั้นที่ 12.5: นิยามฟังก์ชันรันการทดลองและทำไฟล์ตารางแล้ว (ไม่ได้เรียกใช้)')")

M("""
## ขั้นที่ 13: Fitness function และการเลือกน้ำหนัก λ

รายละเอียดการวิเคราะห์อยู่ใน `docs/fitness_function_analysis.md` ขั้นนี้สรุปส่วนที่ต้องใช้ตอบกรรมการ

### 13.1 สูตรที่ทุกอัลกอริทึมใช้ (ตัวเดียวกัน)

    Z = λ1 · L / N  +  λ2 · (1 − D_min / D)          (ยิ่งต่ำยิ่งดี, λ1 = λ2 = 0.5)

| ตัว | ความหมาย | หน่วย |
|---|---|---|
| L | เที่ยวที่ถึงตึกช้ากว่าเวลาเรียน − 5 นาที หรือไม่มีรถพาไป (นักศึกษา × วัน) | เที่ยว/สัปดาห์ |
| N | เที่ยวคาบแรกทั้งหมด = 4,789 (คงที่) | เที่ยว/สัปดาห์ |
| D | ระยะที่รถทุกคันวิ่งต่อวัน รวมช่วงวิ่งเปล่าไปกลับศูนย์ประชุม ตามโครงข่ายถนน | กม./วัน |
| D_min | ขอบล่างของ D = 270 รอบ × วงที่สั้นที่สุด 3.936 กม. = 1,062.72 (คงที่ คำนวณก่อนค้นหา) | กม./วัน |

- **หน่วยสอดคล้องกัน:** L/N เป็นเที่ยว/เที่ยว และ D_min/D เป็นกม./กม. ทั้งสองพจน์จึงไม่มีหน่วยและอยู่ในช่วง 0–1
  (สูตรเดิม (L + 0.5·E/60)/N บวกเที่ยวกับนาที และ D/D_old เกิน 1 ได้ อาจารย์จึงให้แก้ 2026-11-24)
- **C8 (ถึงก่อนเกิน 10 นาที) ไม่อยู่ใน Z:** รายงานแยกเป็น `early_rate` และ `early_min_per_trip`
- **ตัวหารคงที่:** N และ D_min เป็นค่าคงที่ จึงเทียบ Z ข้ามคำตอบและข้ามอัลกอริทึมได้
- **ทุกอัลกอริทึมใช้ Z ตัวเดียวกัน:** GA, SA, PSO และ ACO เรียก `evaluate()` ตัวเดียวกัน ไม่มีตัวไหนแปลง Z เป็นค่าอื่น
- **SA ปรับอุณหภูมิเริ่มเอง:** ตั้งจากข้อมูล (มัธยฐานของคำตอบที่แย่ลงถูกรับ 50%) จึงไม่ขึ้นกับขนาดของ Z เมื่อเปลี่ยน λ
- **ตัวชี้วัดรายงานเท่านั้น (ไม่อยู่ใน Z):** เวลารอที่ตึกเฉลี่ยและสูงสุด, รอบที่ไม่มีรถออก

### 13.2 λ แปลเป็นอัตราแลกเปลี่ยน

แปลงน้ำหนักเป็นภาษาคน: ระยะเพิ่ม 1 กม./วัน มีค่าเท่ากับคนสาย r(λ) = λ2 · D_min · N / (λ1 · D²) เที่ยวต่อสัปดาห์
(ขึ้นกับ D เพราะ f_D ไม่เป็นเส้นตรง ตารางนี้ใช้ D = 1,800 กม./วัน ใกล้ผลของ SA)
""")
K('''
lam_tab = pd.DataFrame({"lambda1": np.round(np.arange(0.9, 0.05, -0.1), 1)})
lam_tab["lambda2"] = (1 - lam_tab.lambda1).round(1)
lam_tab["1 km/day = late trips/week"] = (lam_tab.lambda2 * D_MIN * N / (lam_tab.lambda1 * 1800 ** 2)).round(2)
lam_tab["route 1 km longer (x54 rounds) = late trips/week"] = (lam_tab["1 km/day = late trips/week"] * 54).round(0)
print(f"▶ ขั้นที่ 13.2: N = {N}, D_min = {D_MIN} กม./วัน, ที่ D = 1,800 กม./วัน")
lam_tab
''')
M("""
### 13.3 ผลการกวาด λ (λ1 = 0.1 … 0.9 × 4 อัลกอริทึม × 10 seed)

รันจาก terminal: `python3 scripts/run_experiment.py 2000 10 <λ1>` แต่ละค่า แล้ววิเคราะห์ด้วย `scripts/weight_sweep_analysis.py`
(เซลล์นี้ใช้ผลเท่าที่มีใน `results/weight_sweep/`)

- **กติกาเลือกน้ำหนัก (กำหนดก่อนเห็นผล):** จุด knee ของ Pareto front (แกน f_late vs f_D) คือจุดที่ห่างจากเส้นที่ลากระหว่างสองปลายของ front มากที่สุด
- **ตรวจความทนของข้อสรุป:** อันดับอัลกอริทึม (Friedman) ต้องคงเดิมในทุก λ ข้อสรุปเรื่องอัลกอริทึมจึงไม่ขึ้นกับการเลือกน้ำหนัก
""")
K("import matplotlib\n\n" + src("weight_sweep_analysis.py", names=["SWEEP", "METRICS", "load", "pareto", "knee", "main"]) + '''


if any((d / "runs.csv").exists() for d in SWEEP.glob("lambda_*")):
    print("▶ ขั้นที่ 13.3: วิเคราะห์ผลการกวาด λ ...")
    main()
else:
    print("▶ ขั้นที่ 13.3: ยังไม่มีผลใน results/weight_sweep/ (รันการกวาด λ ก่อน)")
''')

M("""
## ขั้นที่ 14: ความไวต่อขนาดประชากร (POP 20 / 30 / 50)

อาจารย์ขอให้ทุกอัลกอริทึมใช้พารามิเตอร์ที่แฟร์ และให้เข้าใจผลของพารามิเตอร์ (feedback 2026-11-24)
การทดลองหลักใช้ POP = 30 เท่ากันทุกตัว ขั้นนี้รัน GA, PSO, ACO ใหม่ด้วย POP 20 และ 50 โดยคงทุกอย่างอื่นไว้
(λ = 0.5, งบ 2,000, seed 0–9) ส่วน POP 30 ใช้ผลจากการทดลองหลัก

- งบเท่ากัน POP ใหญ่ขึ้นจึงได้รุ่นน้อยลง: POP 20 ≈ 100 รุ่น, POP 30 ≈ 66 รุ่น, POP 50 ≈ 40 รุ่น
- คำถาม 1: POP ทำให้ Z ของแต่ละอัลกอริทึมเปลี่ยนไหม (Friedman เทียบ 20/30/50 จับคู่ตาม seed)
- คำถาม 2: อันดับอัลกอริทึมเหมือนเดิมทุก POP ไหม

รันจาก terminal: `python3 scripts/pop_sensitivity.py` (60 การรัน ประมาณ 15–20 นาที) ผลอยู่ใน `results/pop_sensitivity/`
""")
K("import time\nfrom concurrent.futures import ProcessPoolExecutor\n\n"
  + src("pop_sensitivity.py", names=["MAIN", "OUT", "POPS", "ALGOS", "BUDGET", "one_run", "run", "analyse"])
  .replace("def one_run(", "def pop_one_run(", 1).replace("ex.map(one_run,", "ex.map(pop_one_run,", 1)
  .replace("def run(", "def pop_run(", 1).replace("def analyse(", "def pop_analyse(", 1) + '''


if all((OUT / f"pop_{p}" / "runs.csv").exists() for p in POPS):
    print("▶ ขั้นที่ 14: วิเคราะห์ผลขนาดประชากร ...")
    pop_analyse()
else:
    print("▶ ขั้นที่ 14: ยังไม่มีผลใน results/pop_sensitivity/ (รัน python3 scripts/pop_sensitivity.py ก่อน)")
''')
K('''
from IPython.display import Image
if (OUT / "fig_pop.png").exists():
    display(Image(filename=str(OUT / "fig_pop.png")))
''')

M("""
## ขั้นที่ 15: ความไวต่อพารามิเตอร์ของแต่ละอัลกอริทึม

พารามิเตอร์ของทุกอัลกอริทึมไม่ได้ถูกจูนให้ตัวใดตัวหนึ่ง ขั้นนี้เปลี่ยนพารามิเตอร์หลัก 2 ตัวของ**ทุก**อัลกอริทึม (รวม SA)
ทีละตัว เป็นค่าต่ำและค่าสูง ส่วนอื่นเหมือนการทดลองหลัก (λ = 0.5, งบ 2,000, POP 30, seed 0–9) ค่าฐานใช้ผลจากการทดลองหลัก

| อัลกอริทึม | พารามิเตอร์ | ต่ำ | ฐาน | สูง |
|---|---|---|---|---|
| SA | T_end / T₀ (ลดอุณหภูมิเร็ว/ช้า) | 0.1 | 0.01 | 0.001 |
| SA | จำนวน move ที่ใช้ตั้ง T₀ | 10 | 20 | 50 |
| GA | p_mutation | 0.3 | 0.7 | 1.0 |
| GA | ขนาด tournament | 2 | 3 | 5 |
| PSO | w (move สุ่ม) | 0.3 | 0.6 | 0.9 |
| PSO | c1 = c2 (คัดลอกจาก pbest/gbest) | 0.2 | 0.4 | 0.6 |
| ACO | β (น้ำหนักของระยะ) | 1 | 2 | 4 |
| ACO | ρ (การระเหย) | 0.05 | 0.1 | 0.3 |

- คำถาม 1: แต่ละพารามิเตอร์ทำให้ Z เปลี่ยนอย่างมีนัยสำคัญไหม (Friedman เทียบต่ำ/ฐาน/สูง)
- คำถาม 2: ถ้าทุกอัลกอริทึมได้ค่าที่ดีที่สุดของตัวเอง อันดับยังเหมือนเดิมไหม
  (เข้าข้างทุกตัว เพราะเลือกค่าดีที่สุดบน seed ชุดเดียวกับที่วัดผล ถ้า SA ยังชนะ ข้อสรุปจะแข็งแรง)

รันจาก terminal: `python3 scripts/param_sensitivity.py` (160 การรัน ประมาณ 45 นาที) ผลอยู่ใน `results/param_sensitivity/`
""")
K(src("param_sensitivity.py", names=["MAIN", "OUT", "BUDGET", "GRID", "one_run", "run", "analyse"])
  .replace("def one_run(", "def param_one_run(", 1).replace("ex.map(one_run,", "ex.map(param_one_run,", 1)
  .replace("def run(", "def param_run(", 1).replace("def analyse(", "def param_analyse(", 1) + '''


if (OUT / "runs.csv").exists():
    print("▶ ขั้นที่ 15: วิเคราะห์ผลพารามิเตอร์ ...")
    param_analyse()
    display(Image(filename=str(OUT / "fig_params.png")))
else:
    print("▶ ขั้นที่ 15: ยังไม่มีผลใน results/param_sensitivity/ (รัน python3 scripts/param_sensitivity.py ก่อน)")
''')

M("""
## ขั้นที่ 16: ลำดับการรันทั้งหมดจาก terminal

รันจากโฟลเดอร์โปรเจกต์ ตามลำดับนี้ (ขั้นที่ใช้เวลานานรันเบื้องหลังได้) ทุกคำสั่งให้ผลเดียวกับ notebook นี้

| ลำดับ | คำสั่ง | ขั้นใน notebook | ผลลัพธ์ | เวลาโดยประมาณ |
|---|---|---|---|---|
| 1 | `python3 scripts/build_data.py` | 1–5 | `data/clean/` (schedule, students, points, ระยะถนน) | < 1 นาที |
| 2 | `python3 scripts/road_network.py` | 4.3 | `stop_mapping.csv`, `road_distance_km.csv` | < 1 นาที |
| 3 | `python3 scripts/validate_road_network.py` | 6.1–6.2 | ตรวจระยะถนน | < 1 นาที |
| 4 | `python3 scripts/old_timetable.py` | 7–8 | B_old, D_old, คนสายของตารางเก่า | 1–2 นาที |
| 5 | `python3 scripts/test_simulate.py` | 10.4 | ทดสอบตัวจำลอง (ต้องผ่านทุกข้อ) | < 1 นาที |
| 6 | `python3 scripts/run_experiment.py 2000 10` | 12 | `results/experiment_depot_routing_only/` (λ = 0.5) | ≈ 15 นาที |
| 7 | `python3 scripts/stats.py results/experiment_depot_routing_only` | 12.2 | Friedman, Wilcoxon + Holm | < 1 นาที |
| 8 | `python3 scripts/timetable.py` | 12.3 | ตารางเดินรถ (Excel) | < 1 นาที |
| 9 | `python3 scripts/export_timetable.py results/experiment_depot_routing_only all` | 12.3–12.4 | ตาราง PDF/HTML/Excel + แผนที่ ทุกอัลกอริทึม | 1–2 นาที |
| 10 | `python3 scripts/run_experiment.py 2000 10 <λ1>` สำหรับ λ1 = 0.1 … 0.9 (ยกเว้น 0.5 คัดลอกจากข้อ 6) | 13 | `results/weight_sweep/lambda_<λ1>/` | ≈ 15 นาทีต่อค่า |
| 11 | `python3 scripts/weight_sweep_analysis.py` | 13.3 | Pareto front, knee, อันดับทุก λ | < 1 นาที |
| 12 | `python3 scripts/pop_sensitivity.py` | 14 | `results/pop_sensitivity/` | ≈ 20 นาที |
| 13 | `python3 scripts/param_sensitivity.py` | 15 | `results/param_sensitivity/` | ≈ 45 นาที |
| 14 | `python3 notebooks/make_notebook.py` แล้ว `jupyter nbconvert --to notebook --execute --inplace notebooks/uniflow_ev.ipynb` | ทั้งหมด | notebook นี้ | ≈ 5 นาที |

**กฎ:** ถ้าแก้สูตร Z, ข้อมูล หรือพารามิเตอร์ ต้องรันใหม่ตั้งแต่ลำดับ 5 ลงไป เพราะผลทุกขั้นต่อจากนั้นขึ้นกับสิ่งเหล่านี้
""")

nb = nbf.v4.new_notebook(cells=C, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
nbf.write(nb, "/Users/rattasatonnomdee/Desktop/Uniflow_EV_Final/notebooks/uniflow_ev.ipynb")
print(len(C), "cells")
if MISSING:
    print("no Thai note for:", sorted(set(MISSING)))
