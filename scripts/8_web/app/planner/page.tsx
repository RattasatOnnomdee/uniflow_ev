"use client";
import { useEffect, useState } from "react";
import { DAYS } from "@/lib/data";
import { PLANNER } from "@/lib/planner";
import { dormOf, todayIndex, useProfile, yearOf } from "@/lib/profile";
import ProfileForm from "@/components/ProfileForm";
import { DayCard } from "@/components/DayPlan";

/** "Which bus do I take?": pick dorm + program + year, see the first class of every weekday. */
export default function PlannerPage() {
  const [p, update] = useProfile();
  const [today, setToday] = useState(-1);
  useEffect(() => setToday(todayIndex()), []);

  const dorm = dormOf(p);
  const year = yearOf(p);
  const week = year ? PLANNER.classes[`${p.program}|${year}`] ?? {} : {};
  const ready = !!dorm && !!year;
  const order = today >= 0 ? [today, ...DAYS.keys()].filter((v, k, a) => a.indexOf(v) === k) : [...DAYS.keys()];

  return (
    <>
      <h1>ตารางเดินทางทั้งสัปดาห์</h1>
      <p className="lead">เลือกหอ สาขา และชั้นปี แล้วดูว่าแต่ละวันต้องออกจากหอกี่โมง และขึ้นรถคันไหนให้ทันคาบแรก เว็บจำค่าที่เลือกไว้ในเครื่องนี้</p>
      <ProfileForm p={p} update={update} />

      {!ready && (
        <div className="card planner-empty">
          <b>เริ่มจากเลือกหอ สาขา และชั้นปีด้านบน</b>
          <p className="muted">ตอนนี้มีตารางเรียน {PLANNER.programs.length} สาขาของคณะวิทยาศาสตร์และเทคโนโลยี (ภาคเรียนที่ 1) สาขาอื่นจะเพิ่มเมื่อได้ตารางเรียน</p>
        </div>
      )}

      {ready && (
        <div className="plan-grid">
          {order.map((i) => {
            const d = DAYS[i];
            const opts = week[d.day] ?? [];
            const pick = Math.min(p.picks[d.day] ?? 0, Math.max(opts.length - 1, 0));
            return (
              <DayCard key={d.day} dayIndex={i} isToday={i === today} dorm={dorm!} opts={opts} pick={pick}
                onPick={(k) => update({ picks: { ...p.picks, [d.day]: k } })} />
            );
          })}
        </div>
      )}

      <p className="muted small planner-note">
        เวลาเป็นเวลาในตาราง (รถวิ่ง 40 กม./ชม. จอดป้ายละ 15 วินาที) และรถจะไม่ออกจากป้ายก่อนเวลา ·
        แนะนำให้ถึงป้ายก่อนรถ {PLANNER.rules.early} นาที และถึงตึกก่อนเข้าเรียนอย่างน้อย {PLANNER.rules.margin} นาที ·
        ครอบคลุมเฉพาะคาบแรกของวันของนักศึกษาคณะวิทยาศาสตร์และเทคโนโลยีที่พักหอใน (ต้นแบบจากโครงงาน)
      </p>
    </>
  );
}
