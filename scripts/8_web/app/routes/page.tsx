"use client";
import { useState } from "react";
import { DAYS, NO_PASSENGER, hhmm, stopName } from "@/lib/data";
import { Badge, DayTabs, useDay, StaffNote } from "@/components/ui";
import MapSvg from "@/components/MapSvg";
import { PLANNER } from "@/lib/planner";

const DORM_STOPS = [...new Set(PLANNER.dorms.flatMap((d) => [d.home]))];

export default function RoutesPage() {
  const [di, setDi] = useDay();
  const [sel, setSel] = useState<string | null>(null);
  const [from, setFrom] = useState("");          // dorm stop (picks up there)
  const [to, setTo] = useState("");              // class building (its stop is on the path)
  const day = DAYS[di];
  const shown = day.routes.filter((r) => {
    if (from && !r.path.includes(from)) return false;
    if (to && !r.path.includes(PLANNER.buildings[to])) return false;
    return true;
  });
  const route = sel ? day.routes.find((r) => r.id === sel) ?? null : null;

  return (
    <>
      <StaffNote who="เจ้าหน้าที่" />
      <h1>เส้นทางวัน{day.day}</h1>
      <DayTabs day={di} onChange={(d) => { setDi(d); setSel(null); }} />
      <p className="muted">
        {day.routes.length} เส้นทาง · {day.trips.length} เที่ยว · ใช้รถ {day.buses.length} คันร่วมกันทุกเส้นทาง ·
        กดเส้นทางเพื่อดูป้ายและเวลา (รถวิ่งวนกลับป้ายแรกโดยไม่รับคน)
      </p>
      <div className="controls card">
        <label>จาก
          <select value={from} onChange={(e) => setFrom(e.target.value)}>
            <option value="">ทุกป้ายหอ</option>
            {DORM_STOPS.map((s) => <option key={s} value={s}>{stopName(s)}</option>)}
          </select>
        </label>
        <label>ไป
          <select value={to} onChange={(e) => setTo(e.target.value)}>
            <option value="">ทุกตึก</option>
            {Object.keys(PLANNER.buildings).sort().map((b) => <option key={b} value={b}>ตึก {b}</option>)}
          </select>
        </label>
        <span className="muted small">{shown.length} จาก {day.routes.length} สาย</span>
      </div>
      <div className="split">
        <div className="list">
          {shown.length === 0 && <div className="card muted">ไม่มีสายที่วิ่งจากป้ายนี้ไปตึกนี้ในวัน{day.day}</div>}
          {shown.map((r) => {
            const trips = day.trips.filter((t) => t.route === r.id);
            return (
              <button key={r.id} className={"route-row" + (sel === r.id ? " on" : "")} onClick={() => setSel(sel === r.id ? null : r.id)}>
                <Badge code={r.code} color={r.color} />
                <span className="route-label">
                  {r.label}
                  <small>{trips.length} เที่ยว · ออก {trips.map((t) => hhmm(t.depart)).join(", ")}</small>
                </span>
              </button>
            );
          })}
        </div>
        <div className="side">
          <div className="card"><MapSvg routes={day.routes} highlight={sel} /></div>
          {route && (
            <div className="card">
              <h3><Badge code={route.code} color={route.color} big /> {route.label}</h3>
              <p className="muted small">{route.old ? "ใช้เส้นทางเดิม" : "เส้นทางที่ออกแบบใหม่"} · {route.km} กม. ต่อรอบ (รวมวิ่งกลับ)</p>
              <div className="scroll">
                <table className="tbl tt">
                  <thead>
                    <tr>
                      <th>ป้าย</th>
                      {day.trips.filter((t) => t.route === route.id).map((t) => <th key={t.id} className="num">เที่ยว {t.id + 1}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {route.path.map((s, i) =>
                      NO_PASSENGER.has(s) ? null : (
                        <tr key={i}>
                          <td><span className="dot" style={{ background: route.color }} />{stopName(s)}</td>
                          {day.trips.filter((t) => t.route === route.id).map((t) => <td key={t.id} className="num">{hhmm(t.times[i])}</td>)}
                        </tr>
                      )
                    )}
                    <tr className="muted">
                      <td>กลับถึงป้ายแรก (ช้าสุดที่จำลองได้)</td>
                      {day.trips.filter((t) => t.route === route.id).map((t) => <td key={t.id} className="num">{hhmm(t.end)}</td>)}
                    </tr>
                    <tr className="muted">
                      <td>รถคันที่</td>
                      {day.trips.filter((t) => t.route === route.id).map((t) => <td key={t.id} className="num">{t.bus}</td>)}
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
