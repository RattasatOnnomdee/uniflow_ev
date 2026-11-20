"""Clean the programs' timetables down to class sessions: course id + when it meets.

Input : data/raw/*_ตารางเดียว.csv (6 files), data/raw/CS_*_รวมทุกชั้นปี.xlsx (sheet "คาบเรียน") and
        data/raw/*_รวมทุกชั้นปี_หลักสูตร2566.csv (11 programs added 2026-11-20 incl. BEB, "case" format: one row per
        class of each example study plan; a class row has trip_input_eligible = true, i.e. mode onsite)
Output: data/clean/class_sessions.csv  -> (semester 1 only) program, year, course_id, day, start_time, end_time, building
        data/clean/cleaning_log.csv    -> rows kept/dropped per file and reason

Run: python3 scripts/1_data/clean_sessions.py
"""
from pathlib import Path
import warnings

import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "clean"

WEEKDAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]  # scope: Mon-Fri only

# file -> program label
CSV_FILES = {
    "เคมี_รวมทุกชั้นปี_ตารางเดียว.csv": "เคมี",
    "ฟิสิกส์_รวมทุกชั้นปี_ตารางเดียว.csv": "ฟิสิกส์",
    "ฟิสิกส์อิเล็กทรอนิกส์_รวมทุกชั้นปี_ตารางเดียว.csv": "ฟิสิกส์อิเล็กทรอนิกส์",
    "สิ่งแวดล้อม_รวมทุกชั้นปี_ตารางเดียว.csv": "วิทยาศาสตร์สิ่งแวดล้อม",
    "อาหาร_รวมทุกชั้นปี_ตารางเดียว.csv": "วิทยาศาสตร์และเทคโนโลยีการอาหาร",
    "FIN_รวมทุกชั้นปี_ตารางเดียว.csv": "วิทยาศาสตร์และนวัตกรรมทางอาหาร",
}
XLSX_FILES = {
    "CS_ภาคปกติ_รวมทุกชั้นปี.xlsx": "วิทยาการคอมพิวเตอร์ (ภาคปกติ)",
    "CS_ภาคพิเศษ_รวมทุกชั้นปี.xlsx": "วิทยาการคอมพิวเตอร์ (ภาคพิเศษ)",
}

# 2026-11-20 format: program = major (+ " (ภาคพิเศษ)" for the special programme), read from the file
NEW_GLOB = "*_รวมทุกชั้นปี_หลักสูตร2566.csv"
NEW_COLS = {"course_id": "course_id", "day_name": "day", "start_time": "start_time", "end_time": "end_time",
            "term": "term", "year": "year", "building_id": "building"}

# C1: map each source schema to one schema
TERM = "1"  # scope: semester 1 only (drops semester 2 and summer "3")

THAI_COLS = {"รหัสวิชา": "course_id", "วัน": "day", "เวลาเริ่ม": "start_time",
             "เวลาจบ": "end_time", "ชนิดรายการ": "row_kind", "เทอม": "term",
             "ชั้นปี": "year", "ตึก": "building"}
ENG_COLS = {"course_id": "course_id", "day_name": "day", "start_time": "start_time",
            "end_time": "end_time", "row_kind": "row_kind", "term": "term",
            "year": "year", "building_id": "building"}
CS_COLS = {"วิชา": "course_id", "วัน": "day", "วัน/สถานะ": "day",
           "เริ่ม": "start_time", "จบ": "end_time", "ตึก": "building"}
CLASS_KINDS = {"meeting", "คาบเรียน"}  # C4: everything else is online/project/placeholder


def hhmm(s: pd.Series) -> pd.Series:
    """C2: '8:00', '08:00', '08:00:00' -> '08:00'; anything unparseable -> NaN."""
    t = pd.to_datetime(s.astype(str).str.strip().str[:5], format="%H:%M", errors="coerce")
    return t.dt.strftime("%H:%M")


def load_csv(name: str) -> pd.DataFrame:
    df = pd.read_csv(RAW / name, encoding="utf-8-sig", dtype=str, low_memory=False)
    cols = THAI_COLS if "รหัสวิชา" in df.columns else ENG_COLS
    df = df[list(cols)].rename(columns=cols)  # select first: English files also have a numeric 'day'
    df["is_class"] = df["row_kind"].isin(CLASS_KINDS)
    return df


def load_new(path: Path) -> tuple[pd.DataFrame, str]:
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, low_memory=False)
    major = df["major"].dropna().iloc[0].strip()
    special = "study_program" in df and (df["study_program"] == "ภาคพิเศษ").any()
    program = f"{major} (ภาคพิเศษ)" if special else major
    out = df[list(NEW_COLS)].rename(columns=NEW_COLS)
    out["is_class"] = df["trip_input_eligible"].str.lower().eq("true")   # onsite rows; online/placeholder are not
    return out, program


def load_xlsx(name: str) -> pd.DataFrame:
    df = pd.read_excel(RAW / name, sheet_name="คาบเรียน", header=5, dtype=str)
    is_class = df["มีวันเวลาจริง"] if "มีวันเวลาจริง" in df else df["ต้องเดินทางตามคาบ"]
    ys = df["รหัสชุด"].str.extract(r"_Y(\d)S(\d)_")  # e.g. ..._Y1S1_... -> year "1", term "1"
    df = df.rename(columns=CS_COLS)[["course_id", "day", "start_time", "end_time", "building"]]
    df["is_class"] = is_class.eq("True")
    df["year"], df["term"] = ys[0], ys[1]
    return df


def clean(df: pd.DataFrame, program: str, source: str):
    log = {"source": source, "program": program, "raw_rows": len(df)}

    other_term = df["term"].astype(str).str.strip() != TERM
    log["drop_not_term1"] = int(other_term.sum())
    df = df[~other_term]

    n = len(df)
    df = df[df["is_class"]]                                   # C4
    log["drop_not_a_class"] = n - len(df)

    df = df.assign(course_id=df["course_id"].str.strip().str.upper(),
                   day=df["day"].str.strip(),
                   start_time=hhmm(df["start_time"]),
                   end_time=hhmm(df["end_time"]))
    bad = df[["course_id", "day", "start_time", "end_time"]].isna().any(axis=1)
    log["drop_missing_value"] = int(bad.sum())
    df = df[~bad]

    # C5: building known for almost every class; keep the rest as UNKNOWN (time is still valid)
    b = df["building"].astype(str).str.strip().str.upper()
    unknown = df["building"].isna() | b.isin(["", "N/A", "NAN"])
    log["building_unknown"] = int(unknown.sum())
    df = df.assign(building=b.where(~unknown, "UNKNOWN"))

    sat_sun = ~df["day"].isin(WEEKDAYS)                       # C3
    log["drop_weekend"] = int(sat_sun.sum())
    df = df[~sat_sun]

    bad_time = df["start_time"] >= df["end_time"]
    log["drop_start_after_end"] = int(bad_time.sum())
    df = df[~bad_time]

    df = df[["year", "course_id", "day", "start_time", "end_time", "building"]].drop_duplicates()   # C6
    log["unique_sessions"] = len(df)
    df.insert(0, "program", program)
    return df, log


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts, logs = [], []
    for name, program in CSV_FILES.items():
        d, l = clean(load_csv(name), program, name)
        parts.append(d); logs.append(l)
    for name, program in XLSX_FILES.items():
        d, l = clean(load_xlsx(name), program, name)
        parts.append(d); logs.append(l)
    for path in sorted(RAW.glob(NEW_GLOB)):
        df, program = load_new(path)
        d, l = clean(df, program, path.name)
        parts.append(d); logs.append(l)

    out = pd.concat(parts, ignore_index=True)
    out["day"] = pd.Categorical(out["day"], WEEKDAYS, ordered=True)
    out = out.sort_values(["program", "year", "day", "start_time", "course_id"])
    out.to_csv(OUT / "class_sessions.csv", index=False, encoding="utf-8-sig")

    log = pd.DataFrame(logs)
    log.to_csv(OUT / "cleaning_log.csv", index=False, encoding="utf-8-sig")

    print(log.to_string(index=False))
    print(f"\nclass_sessions.csv: {len(out)} rows, {out['course_id'].nunique()} courses")
    print("buildings:", out["building"].value_counts().to_dict())
    print("start times:", out["start_time"].value_counts().sort_index().to_dict())


if __name__ == "__main__":
    main()
