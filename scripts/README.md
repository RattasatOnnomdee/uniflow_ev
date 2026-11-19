# scripts/: โค้ดเรียงตามลำดับการทำงาน

เลขหน้าโฟลเดอร์คือลำดับขั้น รันทั้งหมดตามลำดับได้ด้วย `bash scripts/run_all.sh` หรือเริ่มจากขั้นที่ต้องการ เช่น `bash scripts/run_all.sh 6`

| ขั้น | โฟลเดอร์ | ไฟล์ | ทำอะไร | ผลลัพธ์ |
|---|---|---|---|---|
| 1 | `1_data/` | `clean_sessions.py` | รวมตารางเรียน 8 แหล่ง | `data/clean/class_sessions.csv` |
| | | `assign_dorms.py` | นักศึกษา 1,124 คน + หอ + ป้าย | `data/clean/students.csv` |
| | | `build_demand.py` | คาบแรกของแต่ละคน + กฎเดิน 500 ม. | `data/clean/demand.csv` |
| | | `build_route_pool.py` | กฎสร้างเส้นทาง + route pool | `data/derived/route_pool.json` |
| 2 | `2_core/` | `sim.py` | ตัวจำลอง (discrete-event) | ไลบรารี ไม่ต้องรัน |
| | | `fleet.py` | นับรถน้อยสุด + ใบงานคนขับ (Hungarian) | |
| | | `fitness.py` | ให้คะแนน สาย → รถ → กม. → รอ | |
| | | `evaluate.py` | วัดผลมาตรฐานเดียว (seed ค้นหา / ทดสอบ) | |
| | | `encoding.py` | ปัญหารายวัน: ยีน [shape, n, δ, h] ↔ เที่ยวรถ | |
| | | `search_common.py` | งบ 4,000 ครั้ง + cache | |
| 3 | `3_algorithms/` | `ga.py`, `sa.py`, `pso.py`, `aco.py` | 4 algorithm | ไลบรารี ไม่ต้องรัน |
| 4 | `4_baseline/` | `run_baseline.py` | ระบบเดิม 5 สาย | `results/baseline/` |
| 5 | `5_tuning/` | `tune.py`, `tune_algo.py` | ปรับจูน (ทำแล้ว ค่าตั้งในโค้ดแล้ว ไม่ต้องรันซ้ำ) | `results/tuning*/` |
| 6 | `6_experiment/` | `run_experiment.py` | การทดลองจริง 5 วิธี × 5 วัน × 5 รอบ | `results/experiment/` |
| | | `report.py` | ตาราง 1–3, Wilcoxon, Friedman, กราฟ (ถูกเรียกโดย run_experiment) | |
| | | `compare_algos.py` | เทียบทีละคู่ (Holm), การลู่เข้า, สายของ GA | `pairwise_*.csv`, `routes_GA.csv` |
| 7 | `7_robustness/` | `sensitivity.py` | ทดสอบความไว ±20% | `results/sensitivity/` |
| | | `robust_test.py` | ทดลองย่อย fitness แบบเผื่อ (ข้อเสนอแนะ) | `results/robust_test/` |
| 8 | `8_web/` | `export_web.py` | ส่งออกตาราง GA, ข้อมูลตัววางแผน, ถนนจริง, เช้าจำลอง GA vs ระบบเดิม, ผลทดสอบความไว เป็น JSON (รันบางส่วนได้: `timetable` / `sensitivity` / `planner` / `map` / `replay`) | `8_web/public/data/` |
| | | (Next.js) | เว็บ: หน้าแรก/วางแผนเดินทาง, แผนที่รถ, ป้ายรถ, เส้นทาง, ใบงานคนขับ, ผลวิจัย, ทดสอบความไว (รายละเอียดและวิธี deploy ใน README หลัก) | `cd scripts/8_web && npm run dev` |

**import ข้ามโฟลเดอร์:** ทุกไฟล์เพิ่มโฟลเดอร์ `1_` ถึง `8_` เข้า `sys.path` เอง จึงรันได้จากที่ไหนก็ได้ เช่น `python3 scripts/6_experiment/run_experiment.py --workers 10` ชื่อไฟล์ต้องไม่ซ้ำกันข้ามโฟลเดอร์
