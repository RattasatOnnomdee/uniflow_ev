# Uniflow EV

จัดสายรถ EV ในมหาวิทยาลัยธรรมศาสตร์ ศูนย์รังสิต ให้นักศึกษาคณะวิทยาศาสตร์และเทคโนโลยีที่พักหอใน (1,124 คน)
ไปถึงคาบแรกทันมากที่สุด โดยรถวิ่งระยะทางน้อยที่สุด แล้วเปรียบเทียบว่า SA, GA, PSO และ ACO จัดเส้นทางได้ดีแค่ไหน
ผลหลักคือ **แบบ D (routing อย่างเดียว)**: 5 สาย สายละ 6 คัน ออกจากจุดพักรถศูนย์ประชุมทุก 10 นาที อัลกอริทึมเลือกแค่เส้นทาง

## อ่านอะไรก่อน

| ไฟล์ | เนื้อหา |
|---|---|
| `docs/project_story_and_QA.md` | เล่าทั้งโครงงานแบบเข้าใจง่าย พร้อมชุดคำถามกรรมการและความรู้ CS ที่เกี่ยวข้อง |
| `docs/problem_definition.md` | นิยามปัญหา สมการ constraints ที่มาของทุกตัวเลข และผลการทดลอง |
| `notebooks/uniflow_ev.ipynb` | รันทุกขั้นตอนตามลำดับพร้อมโค้ดและคำอธิบาย (ขั้นที่ 0–12, ผลหลักอยู่ขั้นที่ 12) |
| `notebooks/make_notebook.py` | ตัวสร้าง notebook (ดึงโค้ดจาก `scripts/`) แก้สคริปต์แล้วรันไฟล์นี้เพื่อสร้าง notebook ใหม่ |

## ลำดับการรัน

```bash
python3 scripts/build_data.py              # 1. ข้อมูลดิบ -> data/clean/ (ตารางเรียน, นักศึกษา, 16 จุดรวมจุดพักรถ, ระยะทาง)
python3 scripts/old_timetable.py           # 2. ค่าอ้างอิงจากตารางรถเก่า: 204 รอบ, 1,130 กม./วัน, คนสาย 41.8%
python3 scripts/test_simulate.py           # 3. ทดสอบตัวจำลองกับกรณีที่คิดมือได้ (13 กรณี)
UNIFLOW_ROUTING_ONLY=1 python3 scripts/run_experiment.py 2000 10               # 4. แบบ D: 5 อัลกอริทึม x 10 ครั้ง (ประมาณ 50 นาที)
python3 scripts/stats.py results/experiment_depot_routing_only                  # 5. Friedman + Wilcoxon
python3 scripts/timetable.py results/experiment_depot_routing_only              # 6. ตารางเดินรถ
python3 scripts/export_timetable.py results/experiment_depot_routing_only all   # 7. ตารางพร้อมใช้ PDF/HTML/Excel ทุกอัลกอริทึม
```

สคริปต์ขั้น 5–7 รู้เองจากชื่อโฟลเดอร์ว่าเป็นแบบไหน

แบบอื่นที่ทดลองไว้เทียบ (ส่วนขยาย):
- แบบ A (เลือกเวลาออกเอง): `python3 scripts/run_experiment.py 2000 10`
- แบบ B (ออกทุก 10 นาที, รถเสริม): `UNIFLOW_HEADWAY=10 python3 scripts/run_experiment.py 2000 10`
- แบบ C (5 สาย × 6 คัน รอบละ 1 คัน): `UNIFLOW_FIXED_FLEET=6 python3 scripts/run_experiment.py 2000 10`
- what-if ตารางเก่าใช้รถวนสายละ 6 คัน: `python3 scripts/old_timetable.py 6`

## โครงสร้าง

```
data/raw/        ข้อมูลจริง (ตารางเรียน, หอใน.xlsx, ป้ายรถ, ตารางรถเก่า)
data/stops/      ตึกหอ -> ป้ายรถ, สถานที่ (ทีมกำหนด)
data/map/        แผนที่ OpenStreetMap
data/clean/      ตารางที่สร้างจาก build_data.py
docs/            เอกสาร และรูปป้ายสายรถเก่าใน docs/reference/
scripts/
  build_data.py      สร้างข้อมูลสะอาด
  old_timetable.py   ค่าอ้างอิงจากตารางรถเก่า
  model.py           ค่าคงที่ของปัญหา และโหลดข้อมูล
  solution.py        รูปแบบคำตอบ ตรวจเงื่อนไข repair สุ่มคำตอบ
  simulate.py        ตัวจำลอง (Sequential Random) -> L, E, B, Z
  test_simulate.py   ทดสอบตัวจำลอง
  moves.py           การเปลี่ยนคำตอบทีละนิด
  algorithms.py      RS, SA, GA, PSO, ACO
  run_experiment.py  รันการทดลอง
  stats.py           ทดสอบทางสถิติ
  timetable.py       ตารางเดินรถ
  export_timetable.py ตารางเดินรถพร้อมใช้ (PDF, HTML, Excel) มีแผนที่แต่ละสาย
results/
  experiment_depot_routing_only/          ผลหลักแบบ D: สถิติ, ตารางเดินรถ, PDF/HTML/Excel (timetables/<ALGO>/ = ของแต่ละอัลกอริทึม)
  experiment_depot_routing_only_v1_1bus/  แบบ D รอบแรก รอบละ 1 คันเสมอ (คนสาย 33%, เก็บไว้เทียบ)
  experiment_depot_fleet6_1bus/           แบบ C
  experiment_depot_free_departures/       แบบ A
  experiment_depot_headway_10/            แบบ B
  experiment_v3_free_departures/          v3 ก่อนเพิ่มจุดพักรถ
  experiment_v1_no_early_rule/            v1 ไม่มีกฎถึงเร็ว (มีช่องโหว่)
  experiment_v2_hard_10min/               v2 ห้ามถึงเร็วเด็ดขาด
  (โฟลเดอร์ที่ไม่ใช่แบบ D เก็บแค่ตัวเลขผล: runs.csv, best.json, histories.csv, stats_*.csv)
```

## ต้องใช้

Python 3 กับ pandas, numpy, scipy, matplotlib, openpyxl (และ osmnx, networkx เฉพาะตอนวัดระยะถนนจริง)
