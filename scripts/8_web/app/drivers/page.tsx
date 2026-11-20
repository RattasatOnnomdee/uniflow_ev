"use client";
import { useState } from "react";
import { DAYS, META, NO_PASSENGER, hhmm, routeOf, stopName } from "@/lib/data";
import { Badge, DayTabs, useDay, StaffNote } from "@/components/ui";

/** Driver run sheets: one card per bus, its trips in order, printable. */
export default function DriversPage() {
  const [di, setDi] = useDay();
  const [bus, setBus] = useState<number | null>(null);
  const [full, setFull] = useState(false);       // every stop of every trip (always when printing)
  const day = DAYS[di];
  const shown = bus ? day.buses.filter((b) => b.bus === bus) : day.buses;

  return (
    <>
      <StaffNote who="เจ้าหน้าที่" />
      <h1>ใบงานคนขับ วัน{day.day}</h1>
      <DayTabs day={di} onChange={(d) => { setDi(d); setBus(null); }} />
      <div className="controls card no-print">
        <label>
          รถ
          <select value={bus ?? ""} onChange={(e) => setBus(e.target.value ? Number(e.target.value) : null)}>
            <option value="">ทุกคัน ({day.buses.length} คัน)</option>
            {day.buses.map((b) => <option key={b.bus} value={b.bus}>คันที่ {b.bus}</option>)}
          </select>
        </label>
        <label className="check"><input type="checkbox" checked={full} onChange={(e) => setFull(e.target.checked)} /> แสดงทุกป้าย</label>
        <button className="btn" onClick={() => window.print()}>พิมพ์</button>
      </div>
      <div className="rule">กฎ: {META.rule} · ทุกคันออกจากและกลับไปที่จุดพักรถ ({stopName(META.depot)})</div>

      <div className={"sheets" + (full ? " full" : "")}>
        {shown.map((b) => (
          <div key={b.bus} className="card sheet">
            <div className="sheet-head">
              <h2>รถคันที่ {b.bus}</h2>
              <div className="muted">
                ออกจากจุดพัก {hhmm(b.leave_depot)} · กลับจุดพัก {hhmm(b.back_depot)} · {b.trips.length} เที่ยว
              </div>
            </div>
            <ol className="sheet-trips">
              {b.trips.map((ti, k) => {
                const t = day.trips[ti];
                const r = routeOf(day, t.route);
                const prev = k > 0 ? day.trips[b.trips[k - 1]] : null;
                const served = r.path.map((s, i) => [s, i] as const).filter(([s]) => !NO_PASSENGER.has(s));
                const lastStop = served[served.length - 1];
                const riders = Math.round(t.riders.reduce((a, v) => a + Math.max(0, v), 0));
                return (
                  <li key={ti}>
                    <div className="sheet-trip-head">
                      <b className="sheet-time">{hhmm(t.depart)}</b>
                      <Badge code={r.code} color={r.color} />
                      <span>{stopName(r.path[0])} → {stopName(lastStop[0])} <b>{hhmm(t.times[lastStop[1]])}</b></span>
                      <span className="muted small">~{riders} คน{prev ? ` · พัก ${Math.round(t.depart - prev.end)} นาที` : ""}</span>
                    </div>
                    <div className="sheet-stops">
                      {r.path.map((s, i) =>
                        NO_PASSENGER.has(s) ? null : (
                          <span key={i} className="sheet-stop">
                            {stopName(s)} <b>{hhmm(t.times[i])}</b>
                            {t.riders[i] >= 0.5 && <small> ↑{Math.round(t.riders[i])}</small>}
                          </span>
                        )
                      )}
                      <span className="sheet-stop muted">วิ่งกลับ {stopName(r.path[0])} (ไม่รับคน)</span>
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
        ))}
      </div>
      <p className="muted small">↑ = จำนวนนักศึกษาที่คาดว่าจะขึ้นที่ป้ายนั้น (เฉลี่ยจากการจำลอง 5 ชุด)</p>
    </>
  );
}
