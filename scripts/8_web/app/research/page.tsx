import Link from "next/link";
import { META, hhmm, DAYS } from "@/lib/data";

const COLS = ["old-mid", "GA", "SA", "PSO", "ACO", "ACO+h"];
const COL_TH: Record<string, string> = { "old-mid": "ระบบเดิม" };

/** Research results (for the committee): the experiment's headline numbers. */
export default function Research() {
  const days = META.days;
  const first = Math.min(...DAYS.map((d) => d.buses[0]?.leave_depot ?? 1e9));
  return (
    <>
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
            <div className="stat-row"><span>สาย (เฉลี่ย)</span><b>{d.late_mean.toFixed(1)}</b></div>
            <div className="stat-row"><span>ระยะวิ่ง</span><b>{d.km.toFixed(0)} กม.</b></div>
          </div>
        ))}
      </div>
      <p className="muted small">
        รถคันแรกออกจากจุดพัก (ศูนย์ประชุม) {hhmm(first)} · "สาย" = เฉลี่ยจากนักศึกษาสุ่ม 5 ชุดที่ algorithm ไม่เคยเห็น
      </p>

      <div className="grid3">
        <Link href="/map?view=compare" className="card link-card"><h3>เทียบกับระบบเดิมบนแผนที่</h3><p>ดูเช้าวันจำลอง: คนรอที่ป้าย คนในรถ และคนสาย ของตารางใหม่เทียบกับระบบเดิม</p></Link>
        <Link href="/sensitivity" className="card link-card"><h3>ถ้าสถานการณ์เปลี่ยน ±20%</h3><p>จำนวนนักศึกษา ความเร็วรถ และเวลาจอดต่างจากแผน ผลเป็นอย่างไร</p></Link>
      </div>

      <h2>เทียบกับระบบเดิมและวิธีอื่น (การทดลองจริง, ค่าเฉลี่ย ± 95% CI)</h2>
      <div className="scroll">
        <table className="tbl">
          <thead>
            <tr>
              <th></th>
              {COLS.map((c) => <th key={c} className={c === META.algo ? "hl" : ""}>{COL_TH[c] ?? c}</th>)}
            </tr>
          </thead>
          <tbody>
            {META.table1.map((r) => (
              <tr key={r.metric}>
                <td>{r.metric}</td>
                {COLS.map((c) => <td key={c} className={c === META.algo ? "hl num" : "num"}>{r[c]}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
