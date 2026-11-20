import Link from "next/link";
import { META, hhmm, DAYS } from "@/lib/data";
import { StaffNote } from "@/components/ui";

const COLS = ["old-mid", "GA", "SA", "PSO", "ACO"];
const COL_TH: Record<string, string> = { "old-mid": "ระบบเดิม" };

/** Columns holding the best value of a row (green). Only the algorithms compete: the old timetable
 *  uses fewer buses but leaves almost half the students late, so it is not "best" on buses. */
function bestCols(values: Record<string, number | undefined>, higherBetter: boolean, digits = 0): Set<string> {
  const f = 10 ** digits;
  const algos = COLS.filter((c) => c !== "old-mid" && values[c] !== undefined);
  const r = (c: string) => Math.round((values[c] as number) * f) / f;      // compare what is shown
  const target = higherBetter ? Math.max(...algos.map(r)) : Math.min(...algos.map(r));
  return new Set(algos.filter((c) => r(c) === target));
}

/** Research results (for the committee): the experiment's headline numbers. */
export default function Research() {
  const days = META.days;
  const first = Math.min(...DAYS.map((d) => d.buses[0]?.leave_depot ?? 1e9));
  return (
    <>
      <StaffNote who="กรรมการและผู้สนใจผลวิจัย" />
      <section className="hero">
        <h1>ผลการวิจัย</h1>
        <p className="lead">
          ตารางรถในเว็บนี้จัดโดย {META.algo} ซึ่งเป็นวิธีที่ดีที่สุดในการทดลองจริง เป้าหมายคือให้นักศึกษาไปถึงคาบแรกทันโดยใช้รถน้อยที่สุด
          ในแต่ละวันใช้รอบที่ดีที่สุดจาก 5 รอบ
        </p>
        <div className="rule">กฎการเดินรถ: {META.rule}</div>
      </section>

      <div className="cards5">
        {days.map((d) => (
          <div key={d.day} className="card stat">
            <div className="stat-day">{d.day}</div>
            <div className="stat-big">{d.buses} <small>คัน</small></div>
            <div className="stat-row"><span>เส้นทาง</span><b>{d.routes}</b></div>
            <div className="stat-row"><span>เที่ยว</span><b>{d.trips}</b></div>
            <div className="stat-row"><span>ผู้โดยสาร</span><b>{d.riders}</b></div>
            <div className="stat-row"><span>ไปเรียนทัน</span><b>{Math.round(d.riders - d.late_mean).toLocaleString()} คน</b></div>
            <div className="stat-row"><span>สาย (เฉลี่ย)</span><b>{Math.round(d.late_mean)} คน</b></div>
          </div>
        ))}
      </div>
      <p className="muted small">
        รถคันแรกออกจากจุดพัก (ศูนย์ประชุม) {hhmm(first)} · "สาย" = เฉลี่ยจากนักศึกษาสุ่ม 5 ชุดที่ algorithm ไม่เคยเห็น
      </p>

      <div className="grid3">
        <Link href="/map?view=compare" className="card link-card"><h3>เทียบกับระบบเดิมบนแผนที่</h3><p>ดูเช้าวันจำลอง: คนรอที่ป้าย คนในรถ และคนสาย ของตารางใหม่เทียบกับระบบเดิม</p></Link>
        {/* sensitivity ±20%: kept in results/ and the report, not shown on the web (team decision 2026-11-20); /sensitivity still builds */}
      </div>

      {META.ontime && (
        <>
          <h2>ไปเรียนทันกี่คน (รายวัน)</h2>
          <p className="muted small">
            นับเฉพาะนักศึกษาที่มีเรียนวันนั้น (จากทั้งหมด 1,124 คน บางคนไม่มีเรียนบางวัน) · ค่าเฉลี่ยจากการทดสอบ 25 ครั้ง · <b>สีเขียว</b> = algorithm ที่พาไปทันมากที่สุดของวันนั้น
          </p>
          <div className="scroll">
            <table className="tbl">
              <thead>
                <tr>
                  <th>วัน</th>
                  {COLS.map((c) => <th key={c} className="num">{COL_TH[c] ?? c}</th>)}
                </tr>
              </thead>
              <tbody>
                {[...META.ontime, {
                  day: "ทั้งสัปดาห์",
                  total: META.ontime.reduce((a, d) => a + d.total, 0),
                  on_time: Object.fromEntries(COLS.map((c) => [c, META.ontime!.reduce((a, d) => a + (d.on_time[c] ?? 0), 0)])),
                }].map((d) => (
                  <tr key={d.day} className={d.day === "ทั้งสัปดาห์" ? "total" : ""}>
                    <td>{d.day === "ทั้งสัปดาห์" ? <b>{d.day}</b> : d.day}</td>
                    {COLS.map((c) => {
                      const best = bestCols(d.on_time, true);
                      const v = d.on_time[c];
                      return (
                        <td key={c} className={best.has(c) ? "best num" : "num"}>
                          {v === undefined ? "–" : <><b>{Math.round(v).toLocaleString()}</b> <small className="muted">/ {d.total.toLocaleString()}</small>
                            <div className="muted small">{((v / d.total) * 100).toFixed(1)}%</div></>}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h2>สรุปผลเทียบกับระบบเดิม</h2>
      <p className="muted small">ค่าเฉลี่ยจากการทดสอบ 25 ครั้ง (5 รอบ × นักศึกษาสุ่ม 5 ชุดที่ algorithm ไม่เคยเห็น) · ช่วงความเชื่อมั่นอยู่ในรายงาน · <b>สีเขียว</b> = algorithm ที่ดีที่สุดของแถวนั้น</p>
      <div className="scroll">
        <table className="tbl">
          <thead>
            <tr>
              <th></th>
              {COLS.map((c) => <th key={c} className="num">{COL_TH[c] ?? c}</th>)}
            </tr>
          </thead>
          <tbody>
            {(META.summary ?? []).map((r) => (
              <tr key={r.key}>
                <td>
                  {r.label}
                  <div className="muted small">{r.sub}</div>
                </td>
                {COLS.map((c) => {
                  const best = bestCols(r.values, false, r.key === "pct" ? 1 : 0);
                  const v = r.values[c];
                  return (
                    <td key={c} className={best.has(c) ? "best num" : "num"}>
                      {v === undefined ? "–" : r.key === "pct" ? `${v.toFixed(1)}%` : v.toLocaleString()}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        ไม่มีระยะวิ่งในตารางนี้ เพราะระบบเดิมวิ่งวนทั้งวัน ส่วนตารางใหม่วิ่งเฉพาะก่อนคาบแรก จึงเทียบกันตรงๆ ไม่ได้
      </p>
    </>
  );
}
