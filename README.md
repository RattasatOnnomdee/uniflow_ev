# Uniflow EV

จัดสายรถ EV ในมหาวิทยาลัยธรรมศาสตร์ ศูนย์รังสิต ให้นักศึกษาคณะวิทยาศาสตร์และเทคโนโลยีที่พักหอใน (1,124 คน)
ไปถึงคาบแรกทันมากที่สุด โดยรถวิ่งระยะทางน้อยที่สุด แล้วเปรียบเทียบว่า SA, GA, PSO และ ACO จัดเส้นทางได้ดีแค่ไหน
โมเดล: 5 สาย สายละ 6 คัน ออกจากจุดพักรถศูนย์ประชุมทุก 10 นาที (07:30–16:20) อัลกอริทึมเลือกแค่เส้นทาง
(แต่ละสายแวะหอไหน ตึกไหน เรียงลำดับอย่างไร) · ระยะถนน (เส้นตรง × 1.35) · 20 กม./ชม. · จอดป้ายละ 50–70 วินาที

## อ่านอะไรก่อน

| ไฟล์ | เนื้อหา |
|---|---|
| `docs/project_story_and_QA.md` | เล่าทั้งโครงงานแบบเข้าใจง่าย พร้อมชุดคำถามกรรมการและความรู้ CS ที่เกี่ยวข้อง |
| `docs/problem_definition.md` | นิยามปัญหา สมการ constraints ที่มาของทุกตัวเลข และผลการทดลอง |
| `notebooks/uniflow_ev.ipynb` | รันทุกขั้นตอนตามลำดับพร้อมโค้ดและคำอธิบาย (ขั้นที่ 0–12, ผลอยู่ขั้นที่ 12) |
| `notebooks/make_notebook.py` | ตัวสร้าง notebook (ดึงโค้ดจาก `scripts/`) แก้สคริปต์แล้วรันไฟล์นี้เพื่อสร้าง notebook ใหม่ |

## ลำดับการรัน

```bash
python3 scripts/build_data.py              # 1. ข้อมูลดิบ -> data/clean/ (ตารางเรียน, นักศึกษา, 15 จุดรวมจุดพักรถ, ระยะทาง)
python3 scripts/old_timetable.py           # 2. ค่าอ้างอิงจากตารางรถเก่า: 204 รอบ/วัน, คนสาย 36.1%
python3 scripts/test_simulate.py           # 3. ทดสอบตัวจำลองกับกรณีที่คิดมือได้ (11 กรณี)
python3 scripts/run_experiment.py 2000 10                                       # 4. 5 อัลกอริทึม x 10 ครั้ง (ประมาณ 50–60 นาที)
python3 scripts/stats.py results/experiment_depot_routing_only                  # 5. Friedman + Wilcoxon
python3 scripts/timetable.py results/experiment_depot_routing_only              # 6. ตารางเดินรถ
python3 scripts/export_timetable.py results/experiment_depot_routing_only all   # 7. ตารางพร้อมใช้ PDF/HTML/Excel ทุกอัลกอริทึม
```

อื่น ๆ: what-if ตารางเก่าใช้รถวนสายละ 6 คัน `python3 scripts/old_timetable.py 6`

ผลของแบบที่ทดลองก่อนหน้า (A, B, C, D รอบแรก, v1–v3) และโค้ดของแบบเหล่านั้น อยู่ใน commit `d7b8424`

## โครงสร้าง

```
data/raw/        ข้อมูลจริง (ตารางเรียน, หอใน.xlsx, ป้ายรถ, ตารางรถเก่า)
data/stops/      ตึกหอ -> ป้ายรถ, สถานที่ (ทีมกำหนด; ตึก C01 ขึ้นที่ป้าย C2)
data/map/        แผนที่ OpenStreetMap
data/clean/      ตารางที่สร้างจาก build_data.py
docs/            เอกสาร และรูปป้ายสายรถเก่าใน docs/reference/
scripts/
  build_data.py      สร้างข้อมูลสะอาด
  old_timetable.py   ค่าอ้างอิงจากตารางรถเก่า
  model.py           ค่าคงที่ของปัญหา และโหลดข้อมูล
  solution.py        รูปแบบคำตอบ ตรวจเงื่อนไข repair สุ่มคำตอบ
  simulate.py        ตัวจำลอง (Sequential Random) -> L, E, B, D (กม.), Z
  test_simulate.py   ทดสอบตัวจำลอง
  moves.py           การเปลี่ยนคำตอบทีละนิด
  algorithms.py      RS, SA, GA, PSO, ACO
  run_experiment.py  รันการทดลอง
  stats.py           ทดสอบทางสถิติ
  timetable.py       ตารางเดินรถ
  export_timetable.py ตารางเดินรถพร้อมใช้ (PDF, HTML, Excel) มีแผนที่แต่ละสาย
results/
  experiment_depot_routing_only/   ผลการทดลอง: runs.csv, best.json, histories.csv, stats_*.csv,
                                   ตารางเดินรถ timetable*.{xlsx,csv,html,pdf}, timetables/<ALGO>/ = ของแต่ละอัลกอริทึม
```

## ต้องใช้

Python 3 กับ pandas, numpy, scipy, matplotlib, openpyxl (และ osmnx, networkx เฉพาะตอนวัดระยะถนนจริง)
