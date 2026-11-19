"use client";
import { useMemo } from "react";
import { DAYS, hhmm, stopName } from "@/lib/data";
import { Badge } from "@/components/ui";
import { PLANNER, accessOf, choose, plansFor, type ClassOpt, type Dorm, type Plan } from "@/lib/planner";

/** One weekday of the student's plan: first class, when to leave the dorm, which bus. */
export function DayCard({ dayIndex, isToday, dorm, opts, pick, onPick }: {
  dayIndex: number; isToday: boolean; dorm: Dorm; opts: ClassOpt[]; pick: number; onPick: (k: number) => void;
}) {
  const day = DAYS[dayIndex];
  const c = opts[pick];
  const acc = c ? accessOf(dorm, c.building) : undefined;
  const plans = useMemo(() => (c && acc && !acc.walk ? plansFor(day, acc, c.start) : []), [day, c, acc]);
  const { main, backup, last, other } = acc ? choose(plans, acc) : {};
  const deadline = c ? c.start - PLANNER.rules.margin : 0;

  return (
    <section className={"card plan-card" + (isToday ? " today" : "")}>
      <div className="plan-head">
        <h3>{day.day}{isToday && <span className="tag">วันนี้</span>}</h3>
        {c && <span className="plan-class">เข้าเรียน <b>{hhmm(c.start)}</b></span>}
      </div>

      {!c && <p className="muted">ไม่มีเรียนวันนี้</p>}

      {c && (
        opts.length > 1 ? (
          <select className="plan-pick" value={pick} onChange={(e) => onPick(Number(e.target.value))} aria-label={`วิชาคาบแรกวัน${day.day}`}>
            {opts.map((o, k) => <option key={k} value={k}>{o.course} · ตึก {o.building}</option>)}
          </select>
        ) : (
          <div className="plan-sub">{c.course} · ตึก {c.building}</div>
        )
      )}

      {c && acc?.walk && (
        <div className="plan-walk">
          <div className="plan-leave">ออกจากหอ <b>{hhmm(deadline - acc.walk_min)}</b></div>
          <p>ตึก {c.building} อยู่ใกล้ เดินไปได้ประมาณ {Math.round(acc.walk_min)} นาที ({Math.round(acc.walk_km * 1000)} ม.) ไม่ต้องรอรถ</p>
        </div>
      )}

      {c && acc && !acc.walk && !main && (
        <div className="plan-none">
          ไม่พบเที่ยวรถที่ไปถึงตึก {c.building} ทันเวลา {hhmm(deadline)} จากป้ายใกล้หอ
          ให้เผื่อเวลาเดิน (~{Math.round(acc.walk_min)} นาที) หรือใช้สายรถปกติของมหาวิทยาลัย
        </div>
      )}

      {c && main && (
        <>
          <div className="plan-leave">ออกจากหอ <b>{hhmm(main.leave)}</b>{!main.safe && <span className="tag warn">เวลาเผื่อน้อย</span>}</div>
          <ol className="steps">
            <li>
              {Math.round(main.accessWalk) > 0
                ? <>เดิน {Math.round(main.accessWalk)} นาที ไปป้าย <b>{stopName(main.board)}</b></>
                : <>รอที่ป้าย <b>{stopName(main.board)}</b></>}
              <small>ถึงป้ายก่อน {hhmm(main.boardTime - PLANNER.rules.early)}</small>
            </li>
            <li>
              ขึ้นรถ <Badge code={main.route.code} color={main.route.color} /> เวลา <b>{hhmm(main.boardTime)}</b>
              <small>{main.route.label} · รถคันที่ {main.trip.bus} · คาดว่าขึ้นป้ายนี้ ~{Math.round(main.riders)} คน</small>
            </li>
            <li>
              ลงป้าย <b>{stopName(main.alight)}</b> {hhmm(main.alightTime)}
              <small>
                {Math.round(main.egressWalk) > 0 ? `เดิน ${Math.round(main.egressWalk)} นาที ` : ""}ถึงตึก {c.building} ~{hhmm(main.arrive)}
                {" "}(ก่อนเข้าเรียน {Math.round(c.start - main.arrive)} นาที)
                {c.start - main.arrive > 30 && " · ไม่มีเที่ยวที่ใกล้เวลาเรียนกว่านี้"}
              </small>
            </li>
          </ol>
          <div className="plan-alt">
            {backup && <Alt label="คันก่อนหน้า (เผื่อรถเต็ม)" p={backup} />}
            {last && <Alt label="คันสุดท้ายที่ยังทัน" p={last} warn />}
            {!backup && !last && <span className="muted small">มีเที่ยวนี้เที่ยวเดียวที่ทัน อย่าพลาด</span>}
          </div>
          {other && (
            <div className="plan-other">
              ทางเลือก: เดิน {Math.round(other.accessWalk)} นาที ไปป้าย{stopName(other.board)} ขึ้น{" "}
              <Badge code={other.route.code} color={other.route.color} /> {hhmm(other.boardTime)} ออกจากหอได้ช้าถึง <b>{hhmm(other.leave)}</b>
            </div>
          )}
        </>
      )}
    </section>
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
