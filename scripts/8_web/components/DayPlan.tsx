"use client";
import { useMemo } from "react";
import { DAYS, hhmm, stopName } from "@/lib/data";
import { Badge } from "@/components/ui";
import { PLANNER, accessOf, choose, plansFor, walkInOf, type ClassOpt, type Dorm, type Plan } from "@/lib/planner";

/** Times come from the planned timetable, not live GPS: shown as "about", give or take this much. */
const SLACK = 5;

/** One weekday of the student's plan: first class, when to leave the dorm, which bus, step by step
 * like a map app's directions. */
export function DayCard({ dayIndex, isToday, dorm, opts, pick, onPick, onSkip }: {
  dayIndex: number; isToday: boolean; dorm: Dorm; opts: ClassOpt[]; pick: number; onPick: (k: number) => void;
  onSkip?: (course: string) => void;
}) {
  const day = DAYS[dayIndex];
  const c = opts[pick];
  const acc = c ? accessOf(dorm, c.building) : undefined;
  const walkIn = c ? walkInOf(c.building) : 0;
  const plans = useMemo(() => (c && acc && !acc.walk ? plansFor(day, acc, c.start, walkIn) : []), [day, c, acc, walkIn]);
  const { main, backup, last, other } = acc ? choose(plans, acc) : {};
  // no bus in time (a typed-in class the timetable was not planned for): the buses that do go there
  const anyBus = useMemo(() => (c && acc && !acc.walk && !main ? plansFor(day, acc, 24 * 60, walkIn) : [])
    .filter((p) => p.board === acc!.board[0].stop || p.accessWalk < 3)
    .sort((a, b) => a.room - b.room).slice(0, 4), [day, c, acc, main, walkIn]);

  return (
    <section className={"card plan-card" + (isToday ? " today" : "")}>
      <div className="plan-head">
        <h3>{day.day}{isToday && <span className="tag">วันนี้</span>}</h3>
        {c && <span className="plan-class">เข้าเรียน <b>{hhmm(c.start)}</b> · ตึก {c.building}</span>}
      </div>

      {!c && <p className="muted">ไม่มีเรียนวันนี้</p>}

      {c && opts.length > 1 && (
        <select className="plan-pick" value={pick} onChange={(e) => onPick(Number(e.target.value))} aria-label={`วิชาคาบแรกวัน${day.day}`}>
          {opts.map((o, k) => <option key={k} value={k}>{o.course} · ตึก {o.building}</option>)}
        </select>
      )}
      {c && (opts.length === 1 || onSkip) && (
        <div className="plan-sub">
          {opts.length === 1 && c.course}
          {onSkip && c.course && <button className="linkish small" onClick={() => onSkip(c.course)}>ไม่ได้เรียน {c.course}?</button>}
        </div>
      )}

      {c && !acc && <div className="plan-none">ยังไม่มีข้อมูลเส้นทางจากหอ {dorm.id} ไปตึก {c.building}</div>}

      {c && acc?.walk && (() => {
        const leave = c.start - walkIn - acc.walk_min;
        return (
          <>
            <div className="plan-headline">
              <span className="ph-main">ออก <b>{hhmm(leave)}</b></span>
              <span className="ph-sub">เดินไปเรียน ไม่ต้องขึ้นรถ</span>
            </div>
            <ol className="tl">
              <Stop time={leave} title={`ออกจากหอ ${dorm.id}`} />
              <Leg kind="walk" text={`เดิน ~${Math.round(acc.walk_min)} นาที (${Math.round(acc.walk_km * 1000)} ม.) + เข้าตึกและขึ้นห้อง ~${Math.round(walkIn)} นาที`} />
              <Stop time={c.start} title="ถึงห้องเรียน" end note={`ตึก ${c.building} · ทันคาบเริ่ม ${hhmm(c.start)}`} />
            </ol>
          </>
        );
      })()}

      {c && acc && !acc.walk && !main && (
        <div className="plan-none">
          ไม่มีรถรับส่งที่พาไปถึงห้องเรียนที่ตึก {c.building} ทัน {hhmm(c.start)} จากป้ายใกล้หอ
          เพราะตารางรถจัดตามเวลาเรียนของนักศึกษาส่วนใหญ่ ให้เผื่อเวลาเดิน (~{Math.round(acc.walk_min)} นาที) หรือใช้สายรถปกติของมหาวิทยาลัย
          {anyBus.length > 0 && (
            <div className="plan-anybus">
              <span>รถที่ไปตึก {c.building} วันนี้:</span>
              {anyBus.map((p) => (
                <span key={p.trip.id}>
                  <Badge code={p.route.code} color={p.route.color} /> ขึ้น {hhmm(p.boardTime)} ที่ป้าย {stopName(p.board)} · ถึงห้อง ~{hhmm(p.room)}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {c && main && acc && <Directions p={main} c={c} dorm={dorm} walkIn={walkIn} walkMin={acc.walk_min} />}

      {c && main && (
        <>
          <div className="plan-alt">
            {backup && <Alt label="คันก่อนหน้า (เผื่อรถเต็ม)" p={backup} />}
            {last && <Alt label="คันสุดท้ายที่ยังทัน" p={last} warn />}
            {!backup && !last && <span className="muted small">มีเที่ยวนี้เที่ยวเดียวที่ทัน อย่าพลาด</span>}
          </div>
          {other && (
            <div className="plan-other">
              ทางเลือก: เดิน {Math.round(other.accessWalk)} นาที ไปป้าย {stopName(other.board)} ขึ้น{" "}
              <Badge code={other.route.code} color={other.route.color} /> {hhmm(other.boardTime)} ออกจากหอได้ช้าถึง <b>{hhmm(other.leave)}</b>
            </div>
          )}
        </>
      )}
    </section>
  );
}

/** "Leave 07:42 · take C5→LC4", then the trip step by step down to the classroom. */
function Directions({ p, c, dorm, walkIn, walkMin }: { p: Plan; c: ClassOpt; dorm: Dorm; walkIn: number; walkMin: number }) {
  const early = PLANNER.rules.early;
  const spare = Math.round(c.start - p.room);
  const walkTo = Math.round(p.accessWalk);
  const walkLeave = c.start - walkIn - walkMin;     // leave time if the student walks all the way instead
  return (
    <>
      <div className="plan-headline" style={{ "--route": p.route.color } as React.CSSProperties}>
        <span className="ph-main">ออก <b>{hhmm(p.leave)}</b></span>
        <span className="ph-sub">
          ขึ้นสาย <Badge code={p.route.code} color={p.route.color} /> {hhmm(p.boardTime)} · ถึงห้อง ~{hhmm(p.room)}
        </span>
        {!p.safe && <span className="ph-warn">เวลาเผื่อน้อย</span>}
      </div>
      <ol className="tl">
        <Stop time={p.leave} title={`ออกจากหอ ${dorm.id}`} />
        <Leg kind="walk" text={walkTo > 0
          ? `เดิน ${walkTo} นาที ไปป้าย ${stopName(p.board)} · ถึงก่อนรถ ${early} นาที`
          : `ลงไปรอที่ป้าย ${stopName(p.board)} · ถึงก่อนรถ ${early} นาที`} />
        <Stop time={p.boardTime} title={<>ขึ้นสาย <Badge code={p.route.code} color={p.route.color} /> ที่ป้าย {stopName(p.board)}</>}
          note={p.route.label} />
        <Leg kind="ride" color={p.route.color} text={`นั่งรถ ${Math.round(p.alightTime - p.boardTime)} นาที`} />
        <Stop time={p.alightTime} title={`ลงป้าย ${stopName(p.alight)}`} />
        <Leg kind="walk" text={(Math.round(p.egressWalk) > 0 ? `เดิน ${Math.round(p.egressWalk)} นาที ไปตึก ${c.building} + ` : "")
          + `เข้าตึกและขึ้นห้อง ~${Math.round(walkIn)} นาที`} />
        <Stop time={p.room} title="ถึงห้องเรียน" end
          note={`ตึก ${c.building} · คาบเริ่ม ${hhmm(c.start)} · เหลือเวลา ${spare} นาที`} />
      </ol>
      {spare > 30 && (
        <div className="plan-early">
          รถคันนี้ถึงก่อนคาบ {spare} นาที เพราะไม่มีเที่ยวที่ใกล้เวลาเรียนกว่านี้
          {walkMin <= 35 && walkLeave > p.leave && <> · หรือเดินไปเอง ~{Math.round(walkMin)} นาที ออก <b>{hhmm(walkLeave)}</b></>}
        </div>
      )}
      <div className="plan-approx muted small">เวลาตามตาราง อาจคลาดเคลื่อน ±{SLACK} นาที</div>
    </>
  );
}

function Stop({ time, title, note, end }: { time: number; title: React.ReactNode; note?: string; end?: boolean }) {
  return (
    <li className={"tl-stop" + (end ? " end" : "")}>
      <span className="tl-time">{end ? "~" : ""}{hhmm(time)}</span>
      <span className="tl-dot" />
      <span className="tl-body">{title}{note && <small>{note}</small>}</span>
    </li>
  );
}

function Leg({ kind, text, color }: { kind: "walk" | "ride"; text: string; color?: string }) {
  return (
    <li className={"tl-leg " + kind} style={color ? ({ "--leg": color } as React.CSSProperties) : undefined}>
      <span className="tl-time" />
      <span className="tl-line" />
      <span className="tl-body">{kind === "walk" ? "🚶 " : "🚌 "}{text}</span>
    </li>
  );
}

export function Alt({ label, p, warn }: { label: string; p: Plan; warn?: boolean }) {
  return (
    <div className={"alt-row" + (warn ? " warn" : "")}>
      <span>{label}</span>
      <span>
        <Badge code={p.route.code} color={p.route.color} /> {hhmm(p.boardTime)}
        <small> · ออกจากหอ {hhmm(p.leave)}</small>
      </span>
    </div>
  );
}
