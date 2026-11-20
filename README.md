# Uniflow EV

จัดเส้นทางและตารางรถ EV ภายใน มธ. ศูนย์รังสิต ให้นักศึกษาคณะวิทยาศาสตร์และเทคโนโลยีที่พักหอในไปถึงคาบแรกทัน (สาย/ไม่สาย) โดยใช้รถน้อยที่สุด เปรียบเทียบ GA, SA, PSO, ACO กับตารางรถเดิม

- **อ่านก่อน:** [docs/Uniflow_EV_System_and_Theory.pdf](docs/Uniflow_EV_System_and_Theory.pdf) อธิบายระบบ ทฤษฎี เหตุผล ผลลัพธ์ และคำถาม-คำตอบทั้งหมด
- **ผลการทดลองหลัก:** [results/experiment/](results/experiment/) (ตารางที่ `table1_summary.csv`)

## โครงสร้างโฟลเดอร์

```
Uniflow_EV_Final/
├── README.md                 ไฟล์นี้
├── docs/                     เอกสาร
│   ├── Uniflow_EV_System_and_Theory.pdf   เอกสารระบบ (อ่านอันนี้)
│   ├── system_and_theory.html             ต้นฉบับของ PDF (แก้ที่นี่แล้วพิมพ์ใหม่)
│   ├── committee_questions.md             คำถามกรรมการที่คาดไว้ + แนวตอบ
│   ├── usability_test.md                  ชุดทดสอบเว็บกับผู้ใช้จริง (โจทย์ + แบบสอบถาม SUS)
│   ├── design/                            เอกสารออกแบบ UX/UI ของเว็บ + ภาพหน้าจอจริง (screens/)
│   └── reference/                         เอกสารอ้างอิงที่ได้มา
│       ├── CS303_Report_68-2_29_pps-r2.pdf   รายงานโครงงาน (วัตถุประสงค์, ขอบเขต)
│       └── route_cards/                      รูปป้ายสายรถเดิม (ความถี่ของแต่ละสาย)
├── data/                     ข้อมูล (ไหลจากบนลงล่าง)
│   ├── raw/                  ข้อมูลดิบตามที่ได้มา ห้ามแก้
│   ├── config/               ตารางจับคู่ที่ทีมกำหนด (หอ→ป้าย, ตึก→ป้าย, เวลาเดินจากป้ายเข้าห้องเรียนรายตึก `walk_in.csv` ใช้เฉพาะเว็บ) แก้ได้โดยไม่ต้องแตะโค้ด
│   ├── map/                  แผนที่ถนนจริงจาก OpenStreetMap
│   ├── clean/                ข้อมูลที่ทำความสะอาดแล้ว (ตารางเรียน, นักศึกษา, ความต้องการเดินทาง)
│   └── derived/              ข้อมูลที่คำนวณต่อ (ระยะทางระหว่างป้าย, สายเดิม, route pool)
├── scripts/                  โค้ด เรียงตามลำดับการทำงาน (เลขหน้าโฟลเดอร์ = ขั้น) · รายละเอียด scripts/README.md
│   ├── run_all.sh            รันทุกขั้นตามลำดับ (bash scripts/run_all.sh [เริ่มขั้นที่])
│   ├── 1_data/               เตรียมข้อมูล → data/clean, data/derived
│   ├── 2_core/               แกนระบบ (ไลบรารี): ตัวจำลอง, นับรถ, fitness, วัดผล, encoding
│   ├── 3_algorithms/         GA, SA, PSO, ACO (ไลบรารี)
│   ├── 4_baseline/           ระบบเดิม → results/baseline
│   ├── 5_tuning/             ปรับจูน (ทำแล้ว) → results/tuning*
│   ├── 6_experiment/         การทดลองจริง + สรุปผล + เทียบทีละคู่ → results/experiment
│   ├── 7_robustness/         ทดสอบความไว + ทดลองย่อยแนวทางแก้ → results/sensitivity, robust_test
│   └── 8_web/                ส่งออกข้อมูล + เว็บ Next.js (วางแผนเดินทาง, แผนที่รถ, ป้ายรถ, ใบงานคนขับ)
├── results/                  ผลลัพธ์
│   ├── baseline/             ระบบเดิม (สายเดิม 5 สาย)
│   ├── tuning/               ปรับจูนการเข้ารหัส (จำนวน seed, จำนวนสาย, รุ่น pool/shape)
│   ├── tuning_algo/          ปรับจูนพารามิเตอร์ GA / SA / PSO / ACO + รอบยืนยัน
│   ├── experiment/           การทดลองจริง (5 algorithm × 5 วัน × 5 รอบ) ← ผลหลัก
│   ├── robust_test/          ทดลองย่อยแนวทางแก้ (docs 11.7)
│   ├── sensitivity/          ทดสอบความไว ±20% (ใช้ตารางเดิม / จัดตารางใหม่ทุก algorithm)
│   ├── logs/                 บันทึกการรันของแต่ละรอบ
│   └── archive/              ผลทดสอบช่วงแรกที่ไม่ใช้แล้ว
└── archive/                  ของเก่าที่ไม่ได้ใช้ในระบบปัจจุบัน (notebook รุ่นแรก, ข้อมูล CS ที่แปลงไว้)
```

## โค้ด (`scripts/`) เรียงตามลำดับการทำงาน

เลขหน้าโฟลเดอร์คือลำดับขั้น (ตารางไฟล์ทั้งหมดอยู่ใน [scripts/README.md](scripts/README.md)) · `2_core/` และ `3_algorithms/` เป็นไลบรารีที่ขั้นอื่นเรียกใช้ ไม่ต้องรันเอง · ทุกไฟล์ import ข้ามโฟลเดอร์ได้เอง รันจากที่ไหนก็ได้

## ลำดับการรัน (ทำซ้ำได้ทั้งหมด)

```bash
bash scripts/run_all.sh        # ทุกขั้น 1 → 8 (~12–15 ชม. บน 10 cores)
bash scripts/run_all.sh 6      # เริ่มจากขั้น 6 (เช่น ข้อมูลไม่เปลี่ยน)
```
หรือทีละไฟล์:
```bash
python3 scripts/1_data/clean_sessions.py
python3 scripts/1_data/assign_dorms.py
python3 scripts/1_data/build_demand.py
python3 scripts/1_data/build_route_pool.py
python3 scripts/4_baseline/run_baseline.py
python3 scripts/6_experiment/run_experiment.py --workers 10                          # ~2-3 ชั่วโมง
python3 scripts/6_experiment/compare_algos.py GA
python3 scripts/7_robustness/sensitivity.py --fixed                                  # ส่วนที่ 1 (~10 นาที)
python3 scripts/7_robustness/sensitivity.py --reopt --workers 10                     # ส่วนที่ 2 GA (~80 นาที)
python3 scripts/7_robustness/sensitivity.py --reopt --workers 10 --algos ACO,PSO,SA  # ส่วนที่ 2 ตัวอื่น (~4.5 ชม., รันต่อจากที่ค้างได้)
python3 scripts/7_robustness/sensitivity.py --summary                                # summary.csv + pairwise.csv + กราฟ
python3 scripts/8_web/export_web.py                                                  # ข้อมูลให้เว็บ
```
ขั้น 5 ปรับจูน (`tune.py`, `tune_algo.py`) ทำแล้ว ค่าที่เลือกตั้งเป็นค่าเริ่มต้นในโค้ดแล้ว ไม่ต้องรันซ้ำ · `7_robustness/robust_test.py` เป็นการทดลองย่อย (ข้อเสนอแนะ) ไม่อยู่ใน run_all

### เว็บ (`scripts/8_web/`, Next.js)

```bash
cd scripts/8_web
npm install        # ครั้งแรกครั้งเดียว
npm run dev        # เปิด http://localhost:3000
```

เว็บเป็น static ทั้งหมด (ไม่มี backend / ฐานข้อมูล): ทุกหน้าอ่านไฟล์ JSON ใน `public/data/` จึงเปิดได้โดยไม่ต้องใช้อินเทอร์เน็ต
ใช้แค่ Next.js 15 + React 19 + TypeScript แผนที่วาดเองด้วย SVG บนถนนจริงจาก OpenStreetMap

| ผู้ใช้ | หน้า | ทำอะไร |
|---|---|---|
| นักศึกษา (เมนูหลัก) | `/` หน้าแรก | ตั้งค่าครั้งเดียว: เลือกหอ แล้วพิมพ์สาขาและชั้นปี (มีรายการให้เลือกขณะพิมพ์ พิมพ์บางส่วนได้ เช่น "เคมี", "ปี 2") แล้วเห็นเส้นทางของคาบถัดไป และรถคันถัดไปที่ป้ายของฉัน |
| | `/planner` ทั้งสัปดาห์ | การ์ด 5 วันแบบแอปแผนที่: "ออก 09:13 · ขึ้นสาย B→LC1+LC4" แล้วไทม์ไลน์ ออกจากหอ → ขึ้นรถ → ลงป้าย → เดินเข้าตึกและขึ้นห้อง → ถึงห้องกี่โมง (±5 นาที) พร้อมคันสำรอง ถ้าไม่มีเที่ยวที่ทัน แสดงเที่ยวที่ไปตึกนั้นในวันนั้นแทน |
| | `/map` แผนที่รถ | รถควรอยู่ตรงไหนตามตาราง (ไม่ใช่ GPS) แตะป้ายดูรถคันถัดไป |
| | `/board` ป้ายรถ | นับถอยหลังรถที่จะมาถึงป้าย |
| เจ้าหน้าที่ (เพิ่มเติม) | `/routes`, `/drivers` | เส้นทางรถแต่ละวัน, ใบงานคนขับ (พิมพ์ได้) |
| กรรมการ (เพิ่มเติม) | `/research`, `/map?view=compare`, `/sensitivity` | ผลการทดลอง, เล่นเช้าจำลองเทียบระบบเดิม, ทดสอบความไว ±20% |

**กฎของตัววางแผน:** ต้องถึง**ห้องเรียน**ก่อนคาบเริ่ม คือถึงป้ายของตึกก่อนคาบเริ่ม `walk_in` นาที (ค่าเริ่ม 5 นาที เท่ากับค่าเผื่อ 5 นาทีของ `build_demand.py` ผลจึงสอดคล้องกับการจำลอง) คันหลักต้องเหลือเวลาอีกอย่างน้อย 5 นาที และให้ถึงป้ายก่อนรถ 3 นาที (หอ สาขา ชั้นปีที่ผู้ใช้ใส่เก็บในเครื่องผู้ใช้เท่านั้น)

ข้อมูลมาจาก `npm run data` (= `python3 scripts/8_web/export_web.py`) ต้องรันใหม่หลังรันการทดลองใหม่ หรือรันบางส่วนได้:

| คำสั่ง | สร้างไฟล์ (`public/data/`) | ใช้กับ |
|---|---|---|
| `export_web.py timetable` | `day0–4.json`, `meta.json` (ตาราง GA, ชื่อสาย, ใบงานคนขับ) | ทุกหน้า |
| `export_web.py sensitivity` | `sensitivity.json` | ทดสอบความไว |
| `export_web.py planner` | `planner.json` (คาบแรกของแต่ละสาขา-ชั้นปี, หอ→ป้าย, กฎขึ้นลงป้าย, เวลาเดินเข้าห้องรายตึกจาก `data/config/walk_in.csv`) | หน้าแรก, ทั้งสัปดาห์ |
| `export_web.py map` | `map.json` (ถนนจริงจาก `data/map/`, ต้องรันหลัง `timetable`) | แผนที่รถ |
| `export_web.py replay` | `replay/GA_*.json`, `replay/old_*.json` (เช้าจำลอง GA vs ระบบเดิม) | แผนที่โหมดเทียบ |

ชื่อสายคงที่ทุกวัน: สายใหม่ใช้ "หอต้นทาง→ป้ายตึก" เช่น `C5+C2→LC4` สีบอกตึกปลายทาง สายเดิมใช้เลขและสีจริง (ฟังก์ชัน `route_name()` ใน `export_web.py`)

#### ทดสอบบนมือถือในวง Wi-Fi เดียวกัน (ไม่ต้อง deploy)

```bash
ipconfig getifaddr en0                       # IP ของเครื่อง
npm --prefix scripts/8_web run dev -- -H 0.0.0.0
```
แล้วเปิด `http://<IP>:3000` บนมือถือ (Wi-Fi มหาวิทยาลัยบางวงกันเครื่องคุยกัน ใช้ hotspot แทนได้)

#### Deploy (Vercel)

`npm run build` ผ่านแล้ว ทุกหน้าเป็น static ไม่ต้องรัน Python บนเซิร์ฟเวอร์ ใช้แค่โฟลเดอร์ `scripts/8_web` (ต้องมี `public/data/` ที่ export แล้ว)

- **CLI:** `cd scripts/8_web && npx vercel` (ครั้งแรกให้ล็อกอิน) แล้ว `npx vercel --prod` เป็นลิงก์หลัก ทุกครั้งที่ข้อมูลเปลี่ยน: `npm run data` แล้ว `npx vercel --prod`
- **GitHub:** push ขึ้น repo (แนะนำ private) → vercel.com → Add New Project → **Root Directory = `scripts/8_web`** → Deploy (commit `public/data/` ด้วย)
- ลิงก์ Vercel เปิดได้ทุกคน: ข้อมูลที่ออกไปคือรหัสวิชา เวลาเรียนรายสาขา-ชั้นปี รายชื่อหอ และผลการจำลอง (ไม่มีชื่อหรือรหัสนักศึกษา) ถ้าไม่ต้องการให้สาธารณะเห็น ตั้งรหัสผ่านใน Vercel (Deployment Protection) และถามอาจารย์ก่อนเผยแพร่ตารางเรียน
- ห้องสอบไม่มีเน็ต: เตรียม `npm run dev` บนเครื่องไว้สำรอง

## ผลลัพธ์: ไฟล์ไหนตอบคำถามอะไร

| คำถาม | ไฟล์ |
|---|---|
| แต่ละวิธีสายกี่คน ใช้รถกี่คัน วิ่งกี่ กม. | `results/experiment/table1_summary.csv` |
| แยกรายวัน | `table2_by_day.csv`, `fig_late_by_day.png` |
| สายเพราะอะไร | `table3_causes.csv`, `fig_causes.png` |
| ดีกว่าระบบเดิมจริงไหม (สถิติ) | `vs_old-mid_by_day.csv` (Wilcoxon), `friedman.csv` |
| สายตามวันและเวลาเริ่มคาบ | `fig_heatmap_<วิธี>.png` |
| เส้นทางและเวลาออกรถที่ได้ | `schedules.csv`, `schedules/*.npy` |
| algorithm ไหนดีกว่ากัน (ทีละคู่) | `pairwise_late.csv`, `pairwise_buses.csv`, `pairwise_km.csv` |
| การลู่เข้าของ algorithm | `histories.csv`, `fig_convergence.png` |
| วิธีที่ดีที่สุด (GA) ใช้กี่สาย กี่คัน รายวัน | `routes_GA.csv` |
| ถ้าคน/ความเร็ว/เวลาจอดต่างจากแผน ±20% | `results/sensitivity/summary.csv`, `fig_sensitivity.png` |
| ในแต่ละสถานการณ์ algorithm ไหนดีกว่า (สถิติ) | `results/sensitivity/pairwise.csv` |

## ข้อมูลดิบ (`data/raw/`)

| ไฟล์ | ใช้ทำอะไร |
|---|---|
| `real_data.xlsx` | จำนวนนักศึกษาคณะวิทย์ฯ ในหอใน (1,124 คน) |
| `CS_*.xlsx`, `*_รวมทุกชั้นปี_ตารางเดียว.csv` | ตารางเรียน 7 สาขา (CS แยกภาคปกติ/พิเศษ) |
| `stops.csv`, `routes.json`, `tu_ngv_stations.csv`, `bus.csv` | ป้าย สายเดิม และค่ารถ ที่ใช้สร้างไฟล์ใน `data/derived/` ช่วงแรกของโครงงาน (สคริปต์ปัจจุบันอ่านจาก `data/derived/` แทน) |
