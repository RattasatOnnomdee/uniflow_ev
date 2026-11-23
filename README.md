# Uniflow EV

จัดสายรถ EV ในมหาวิทยาลัยธรรมศาสตร์ ศูนย์รังสิต ให้นักศึกษาคณะวิทยาศาสตร์และเทคโนโลยีที่พักหอใน (1,124 คน)
ไปถึงคาบแรกทันมากที่สุด โดยใช้รอบรถน้อยที่สุด แล้วเปรียบเทียบอัลกอริทึม SA, GA, PSO และ ACO
รถทุกคันออกจากและกลับมาที่จุดพักรถศูนย์ประชุม

## อ่านอะไรก่อน

| ไฟล์ | เนื้อหา |
|---|---|
| `docs/project_story_and_QA.md` | เล่าทั้งโครงงานแบบเข้าใจง่าย พร้อมชุดคำถามกรรมการและความรู้ CS ที่เกี่ยวข้อง |
| `docs/problem_definition.md` | นิยามปัญหา สมการ constraints ที่มาของทุกตัวเลข และผลการทดลอง |
| `notebooks/uniflow_ev.ipynb` | รันทุกขั้นตอนตามลำดับพร้อมโค้ดและคำอธิบาย (ขั้นที่ 0–12) |
| `notebooks/make_notebook.py` | ตัวสร้าง notebook (ดึงโค้ดจาก `scripts/`) แก้สคริปต์แล้วรันไฟล์นี้เพื่อสร้าง notebook ใหม่ |

## ลำดับการรัน

```bash
python3 scripts/build_data.py              # 1. ข้อมูลดิบ -> data/clean/ (ตารางเรียน, นักศึกษา, 16 จุดรวมจุดพักรถ, ระยะทาง)
python3 scripts/old_timetable.py           # 2. ค่าอ้างอิงจากตารางรถเก่า: B_old = 204, คนสาย 41.8%
python3 scripts/test_simulate.py           # 3. ทดสอบตัวจำลองกับกรณีที่คิดมือได้ (9 กรณี)
python3 scripts/run_experiment.py 2000 10  # 4. แบบ A: รัน 5 อัลกอริทึม x 10 ครั้ง (ประมาณ 25 นาที)
UNIFLOW_HEADWAY=10 python3 scripts/run_experiment.py 2000 10   # 4b. แบบ B: ออกทุก 10 นาที
python3 scripts/stats.py results/experiment_depot_free_departures           # 5. Friedman + Wilcoxon
python3 scripts/timetable.py results/experiment_depot_free_departures       # 6. ตารางเดินรถแบบตารางรถไฟ
python3 scripts/export_timetable.py results/experiment_depot_free_departures   # 7. ตารางพร้อมใช้ PDF/HTML/Excel
```

ขั้น 5–7 ใช้กับโฟลเดอร์ `results/experiment_depot_headway_10` ได้เหมือนกัน (สคริปต์รู้เองจากชื่อโฟลเดอร์ว่าเป็นแบบทุก 10 นาที)

อื่น ๆ:
- trade-off ของน้ำหนัก: `python3 scripts/run_experiment.py 2000 10 0.5` (และ 0.9)
- what-if ตารางเก่าใช้รถวนสายละ 6 คัน: `python3 scripts/old_timetable.py 6`

## โครงสร้าง

```
data/raw/        ข้อมูลจริง (ตารางเรียน, หอใน.xlsx, ป้ายรถ, ตารางรถเก่า)
data/config/     ตึกหอ -> ป้ายรถ (ทีมกำหนด)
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
  experiment_depot_free_departures/  ผลหลักแบบ A: จุดพักรถศูนย์ประชุม + อัลกอริทึมเลือกเวลาออก (λ1 = 0.7)
  experiment_depot_headway_10/       ผลหลักแบบ B: จุดพักรถ + ออกทุก 10 นาที (สายละไม่เกิน 10 คัน)
  experiment_v3_free_departures/     v3 ก่อนเพิ่มจุดพักรถ (เก็บไว้เทียบ)
  experiment_v3_lambda_0.5|0.9/      trade-off ของน้ำหนัก (v3)
  experiment_v1_no_early_rule/       ผลก่อนเพิ่มกฎถึงเร็ว (มีช่องโหว่ เก็บไว้เทียบ)
  experiment_v2_hard_10min/          ผลกฎแบบห้ามเด็ดขาด (เก็บไว้เทียบ)
```

## ต้องใช้

Python 3 กับ pandas, numpy, scipy, matplotlib, openpyxl (และ osmnx, networkx เฉพาะตอนวัดระยะถนนจริง)
