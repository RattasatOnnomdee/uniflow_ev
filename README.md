# Uniflow EV

จัดสายรถ EV ในมหาวิทยาลัยธรรมศาสตร์ ศูนย์รังสิต ให้นักศึกษาคณะวิทยาศาสตร์และเทคโนโลยีที่พักหอใน (1,124 คน)
ไปถึงคาบแรกทันมากที่สุด โดยรถวิ่งระยะทางน้อยที่สุด แล้วเปรียบเทียบว่า SA, GA, PSO และ ACO จัดเส้นทางได้ดีแค่ไหน
โมเดล: 5 สาย สายละ 6 คัน ออกจากจุดพักรถศูนย์ประชุมทุก 10 นาที (07:30–16:20) อัลกอริทึมเลือกแค่เส้นทาง
(แต่ละสายแวะหอไหน ตึกไหน เรียงลำดับอย่างไร) · ระยะตามโครงข่ายถนนจริง (OpenStreetMap, ขับชิดซ้าย) · 20 กม./ชม. · จอดป้ายละ 50–70 วินาที

**Objective (2026-11-25):** Z = 0.5 · L/N + 0.5 · (1 − D_min/D) ทั้งสองพจน์ไม่มีหน่วย อยู่ในช่วง 0–1 (สมการทั้งหมดใน `docs/mathematical_model.md`)

**ผลหลัก (λ1 = 0.5, 10 การรัน):** SA ดีที่สุด (Z 0.234, คนสาย 5.8%, 1,808 กม./วัน) > ACO ≳ GA > PSO (Friedman p = 6.6 × 10⁻⁶)
ตารางรถเก่า: Z 0.317, คนสาย 35.0%, 1,485 กม./วัน ระบบใหม่ลดคนสายราว 6 เท่า แต่วิ่งมากกว่า 22%
อันดับนี้คงเดิมทุกค่า λ (0.1–0.9), ทุกขนาดประชากร (20/30/50) และเมื่อเปลี่ยนพารามิเตอร์ของแต่ละอัลกอริทึม

## Notebook กับ scripts: ใช้อะไรตอนไหน

| ต้องการ | ใช้ |
|---|---|
| **อ่านทำความเข้าใจระบบและโค้ดทั้งหมด** | เปิด `notebooks/uniflow_ev.ipynb` อย่างเดียวพอ โค้ดทุกบรรทัดของระบบอยู่ในนั้น เรียงตามลำดับการทำงาน 1 ฟังก์ชันต่อ 1 เซลล์ พร้อมคำอธิบายภาษาไทย |
| **รันการทดลองจริง** | ใช้ `scripts/` ตามลำดับด้านล่าง (หรือขั้นที่ 16 ใน notebook) โค้ดชุดเดียวกัน แต่รันหลาย process พร้อมกันได้ (1–2 ชั่วโมงแทน 7–8 ชั่วโมง) |
| **แก้โค้ด** | แก้ที่ `scripts/` (ต้นฉบับ) แล้วรัน `python3 notebooks/make_notebook.py` notebook จะดึงโค้ดใหม่มาเอง อย่าแก้โค้ดใน notebook ตรง ๆ เพราะจะถูกเขียนทับ |

## อ่านอะไรก่อน

| ไฟล์ | เนื้อหา |
|---|---|
| `docs/project_story_and_QA.md` | เล่าทั้งโครงงานแบบเข้าใจง่าย พร้อมชุดคำถามกรรมการและความรู้ CS ที่เกี่ยวข้อง |
| `docs/problem_definition.md` | นิยามปัญหา สมการ constraints ที่มาของทุกตัวเลข และผลการทดลอง |
| `docs/mathematical_model.md` | แบบจำลองทางคณิตศาสตร์: เซต, ตัวแปร, objective, constraint C1–C12, seed, พารามิเตอร์ และผลทดสอบความไว |
| `docs/fitness_function_analysis.md` | วิเคราะห์ fitness function และผลกวาด λ (ข้อ 12 = สูตรปัจจุบัน) |
| `notebooks/uniflow_ev.ipynb` | ทุกขั้นตอนตามลำดับพร้อมโค้ดและคำอธิบาย (ขั้นที่ 0–16: ผลหลักขั้นที่ 12, λ ขั้นที่ 13, ความไวขั้นที่ 14–15, คำสั่งรันขั้นที่ 16) |
| `notebooks/make_notebook.py`, `function_notes.py` | ตัวสร้าง notebook (ดึงโค้ดจาก `scripts/`) และคำอธิบายภาษาไทยของแต่ละฟังก์ชัน |

## ลำดับการรัน

```bash
python3 scripts/build_data.py              # 1. ข้อมูลดิบ -> data/clean/ (ตารางเรียน, นักศึกษา, 15 จุดรวมจุดพักรถ, ระยะถนนผ่าน road_network.py)
python3 scripts/validate_road_network.py   #    ตรวจระยะถนน -> results/road_network_validation/report.txt
python3 scripts/old_timetable.py           # 2. ค่าอ้างอิงจากตารางรถเก่า: 204 รอบ/วัน, 1,485.2 กม./วัน, คนสาย 35.0%
python3 scripts/test_simulate.py           # 3. ทดสอบตัวจำลองกับกรณีที่คิดมือได้ (15 กรณี)
python3 scripts/run_experiment.py 2000 10                                       # 4. 4 อัลกอริทึม x 10 ครั้ง, λ1 = 0.5 (รวมประมาณ 15 นาที)
python3 scripts/stats.py results/experiment_depot_routing_only                  # 5. Friedman + Wilcoxon
python3 scripts/timetable.py results/experiment_depot_routing_only              # 6. ตารางเดินรถ
python3 scripts/export_timetable.py results/experiment_depot_routing_only all   # 7. ตารางพร้อมใช้ PDF/HTML/Excel ทุกอัลกอริทึม
python3 scripts/run_experiment.py 2000 10 <λ1>                                  # 8. กวาด λ1 = 0.1 … 0.9 ทีละค่า (ค่าละประมาณ 15 นาที)
python3 scripts/weight_sweep_analysis.py                                        # 9. Pareto front, knee, อันดับต่อ λ
python3 scripts/pop_sensitivity.py                                              # 10. ความไวต่อขนาดประชากร (ประมาณ 20 นาที)
python3 scripts/param_sensitivity.py                                            # 11. ความไวต่อพารามิเตอร์ (ประมาณ 1.5 ชั่วโมง)
python3 notebooks/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace notebooks/uniflow_ev.ipynb   # 12. notebook
```

อื่น ๆ:

- what-if ตารางเก่าใช้รถวนสายละ 6 คัน `python3 scripts/old_timetable.py 6`
- ผลกวาด λ ของสูตร Z เดิม (ก่อน 2026-11-25) อยู่ใน `results/weight_sweep_v1_old_Z/`

ผลของแบบที่ทดลองก่อนหน้า (A, B, C, D รอบแรก, v1–v3) และโค้ดของแบบเหล่านั้น อยู่ใน commit `d7b8424`
ผลของแบบเส้นตรง × 1.35 (ก่อน 2026-11-24) อยู่ใน commit `02027cc`

## โครงสร้าง

```
data/raw/        ข้อมูลจริง (ตารางเรียน, หอใน.xlsx, ป้ายรถ, ตารางรถเก่า)
data/stops/      ตึกหอ -> ป้ายรถ, สถานที่ (ทีมกำหนด; ตึก C01 ขึ้นที่ป้าย C2)
data/map/        แผนที่ OpenStreetMap (tu_rangsit_drive.graphml = โครงข่ายถนนสำหรับรถ)
data/clean/      ตารางที่สร้างจาก build_data.py
docs/            เอกสาร และรูปป้ายสายรถเก่าใน docs/reference/
scripts/
  build_data.py      สร้างข้อมูลสะอาด
  road_network.py    ระยะตามโครงข่ายถนนระหว่างป้าย (ปักป้ายลงถนน, ขับชิดซ้าย, shortest path)
  validate_road_network.py  ตรวจระยะถนนและความเป็นไปได้ของเส้นทาง
  old_timetable.py   ค่าอ้างอิงจากตารางรถเก่า
  model.py           ค่าคงที่ของปัญหา และโหลดข้อมูล
  solution.py        รูปแบบคำตอบ ตรวจเงื่อนไข repair สุ่มคำตอบ
  simulate.py        ตัวจำลอง (Sequential Random) -> L, D (กม.), ถึงก่อนเกิน 10 นาที, Z
  test_simulate.py   ทดสอบตัวจำลอง
  moves.py           การเปลี่ยนคำตอบทีละนิด
  algorithms.py      SA, GA, PSO, ACO
  run_experiment.py  รันการทดลอง
  stats.py           ทดสอบทางสถิติ
  weight_sweep_analysis.py  วิเคราะห์ผลกวาด λ (Pareto, knee, อันดับต่อ λ)
  pop_sensitivity.py   ความไวต่อขนาดประชากร (POP 20 / 30 / 50)
  param_sensitivity.py ความไวต่อพารามิเตอร์ของแต่ละอัลกอริทึม
  timetable.py       ตารางเดินรถ
  export_timetable.py ตารางเดินรถพร้อมใช้ (PDF, HTML, Excel) มีแผนที่แต่ละสาย
results/
  experiment_depot_routing_only/   ผลการทดลอง: runs.csv, best.json, histories.csv, stats_*.csv,
                                   ตารางเดินรถ timetable*.{xlsx,csv,html,pdf}, timetables/<ALGO>/ = ของแต่ละอัลกอริทึม
  weight_sweep/                    ผลกวาด λ1 = 0.1–0.9, กราฟ Pareto (weight_sweep_v1_old_Z/ = สูตรเดิม)
  pop_sensitivity/, param_sensitivity/   ผลทดสอบความไว
  road_network_validation/         ผลตรวจระยะถนน
```

## ต้องใช้

Python 3 กับ pandas, numpy, scipy, matplotlib, openpyxl และ osmnx, networkx, shapely, pyproj (สำหรับ `road_network.py` ตอนสร้างข้อมูล)
