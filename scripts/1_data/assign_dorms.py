"""Create the student list and give each student a dorm building, evenly.

Assumptions (write these in the report, section 1.4):
  - Total students = 1,124: every Faculty of Science and Technology student living in the campus
    dorms (data/raw/real_data.xlsx, row "Faculty of Science and Technology").
  - Equal share: 1,124 / 11 programs of the faculty = 102 each (the remainder goes one each to
    the first programs), then / 4 years = 25-26 per year. Computer Science counts as one program
    and is split in half: ภาคปกติ and ภาคพิเศษ (51 each, then / 4 years).
  - 7 programs have timetables (data/clean/class_sessions.csv). The other 4 are "pending": their
    students already get a dorm, but have no trips until their timetables are added.
  - Each dorm building waits at one stop (data/config/dorm_stop.csv): B -> Dorm, C01 -> Dorm_C1,
    C02-C03 -> Dorm_C2, C04-C06 -> Dorm_C5, C07-C11 -> Dorm_C9, E/F/M -> Green (E is next to M).
  - Dorm buildings are the ones where science students live in real_data.xlsx (26 buildings);
    each building gets the same number of students (+-1), with programs and years mixed.

Output: data/clean/students.csv      -> student_id, program, year, has_timetable, dorm, home_stop, alt_stop
        data/clean/dorm_summary.csv  -> students per dorm building

Run: python3 scripts/1_data/assign_dorms.py   (after scripts/1_data/clean_sessions.py)
"""
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[2]
CLEAN = ROOT / "data" / "clean"
SEED = 2566
YEARS = 4
# the faculty's programs with a timetable (18 since 2026-11-20; it was 11 with 4 still waiting);
# a tuple = one program split evenly into tracks. Assumption: every program has the same number of
# dorm students (no per-program numbers are available).
PROGRAMS = [
    "เคมี",
    "ฟิสิกส์",
    "ฟิสิกส์อิเล็กทรอนิกส์",
    "วิทยาศาสตร์สิ่งแวดล้อม",
    "วิทยาศาสตร์และเทคโนโลยีการอาหาร",
    "วิทยาศาสตร์และนวัตกรรมทางอาหาร",
    ("วิทยาการคอมพิวเตอร์ (ภาคปกติ)", "วิทยาการคอมพิวเตอร์ (ภาคพิเศษ)"),
    "คณิตศาสตร์",
    "คณิตศาสตร์ประยุกต์",
    "คณิตศาสตร์การจัดการ (ภาคพิเศษ)",
    "วิทยาการจัดการเรียนรู้คณิตศาสตร์ (ภาคพิเศษ)",
    "วิทยาการวิเคราะห์ข้อมูล (ภาคพิเศษ)",
    "สถิติศาสตร์",
    "วัสดุศาสตร์",
    "วิทยาศาสตร์และเทคโนโลยีสิ่งทอ",
    "เทคโนโลยีการเกษตร",
    "เทคโนโลยีเพื่อการพัฒนายั่งยืน",
    "เทคโนโลยีพลังงานชีวภาพและการแปรรูปเคมีชีวภาพ (ภาคพิเศษ)",   # BEB, added 2026-11-20
    "วิทยาการประกันภัย (ภาคพิเศษ)",                               # added 2026-11-20 (last program)
]
EXCLUDE_DORMS = set()   # dorm buildings to leave out (none: E01/E02 use the Green stop)


def read_dorms():
    """Dorm buildings + total science students from the pivot table in real_data.xlsx."""
    x = pd.read_excel(ROOT / "data" / "raw" / "real_data.xlsx", header=None, dtype=str)
    header_row = x.index[x[0] == "Row Labels"][0]
    sci_row = x.index[x[0] == "Faculty of Science and Technology"][0]
    header, sci = x.loc[header_row], x.loc[sci_row]
    counts = {header[c]: int(sci[c]) for c in x.columns[1:]
              if header[c] != "Grand Total" and pd.notna(sci[c])}   # skip buildings with no science students
    dorms = [d for d in counts if d not in EXCLUDE_DORMS]
    return dorms, sum(counts[d] for d in dorms)


def split(n, k):
    """n into k near-equal whole parts, the bigger parts first: split(102, 4) -> [26, 26, 25, 25]."""
    base, extra = divmod(n, k)
    return [base + (i < extra) for i in range(k)]


def make_groups(total):
    """(program, year, size) rows: total / programs, each track / years."""
    rows = []
    for prog, n in zip(PROGRAMS, split(total, len(PROGRAMS))):
        tracks = prog if isinstance(prog, tuple) else (prog,)
        for track, m in zip(tracks, split(n, len(tracks))):
            for year, size in enumerate(split(m, YEARS), start=1):
                rows.append((track, str(year), size))
    return pd.DataFrame(rows, columns=["program", "year", "size"])


def main():
    dorms, total = read_dorms()
    groups = make_groups(total)
    sessions = pd.read_csv(CLEAN / "class_sessions.csv", encoding="utf-8-sig", dtype=str)
    unknown = set(sessions["program"]) - set(groups["program"])
    assert not unknown, f"timetable programs not in PROGRAMS: {unknown}"
    groups["has_timetable"] = groups["program"].isin(set(sessions["program"]))

    students = groups.loc[groups.index.repeat(groups["size"]), ["program", "year", "has_timetable"]]
    students = students.reset_index(drop=True)
    students.insert(0, "student_id", [f"S{i + 1:04d}" for i in range(len(students))])

    # shuffle, then deal dorms round-robin -> every dorm gets total/len(dorms) students (+-1)
    rng = np.random.default_rng(SEED)
    order = rng.permutation(len(students))
    students.loc[order, "dorm"] = [dorms[i % len(dorms)] for i in range(len(students))]

    stops = pd.read_csv(ROOT / "data" / "config" / "dorm_stop.csv", dtype=str)[["dorm", "home_stop", "alt_stop"]]
    missing = set(dorms) - set(stops["dorm"])
    assert not missing, f"no stop for dorm buildings {missing}: add them to data/config/dorm_stop.csv"
    students = students.merge(stops, on="dorm", how="left")
    students.to_csv(CLEAN / "students.csv", index=False, encoding="utf-8-sig")

    summary = students["dorm"].value_counts().reindex(dorms).rename_axis("dorm").reset_index(name="students")
    summary.to_csv(CLEAN / "dorm_summary.csv", index=False, encoding="utf-8-sig")

    has = students["has_timetable"]
    print(f"{len(students)} students in {len(dorms)} dorm buildings: {has.sum()} with a timetable, "
          f"{(~has).sum()} pending (no timetable yet)")
    print("students per dorm:", summary.set_index("dorm")["students"].to_dict())
    print(students.groupby(["program"])["year"].value_counts().unstack(fill_value=0).assign(
        total=lambda t: t.sum(axis=1)).to_string())


if __name__ == "__main__":
    main()
