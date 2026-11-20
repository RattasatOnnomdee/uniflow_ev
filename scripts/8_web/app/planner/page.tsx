"use client";
import { useEffect, useState } from "react";
import { DAYS } from "@/lib/data";
import { PLANNER } from "@/lib/planner";
import { dormOf, todayIndex, useProfile, weekOf, yearOf } from "@/lib/profile";
import ProfileForm, { CourseList } from "@/components/ProfileForm";
import { DayCard } from "@/components/DayPlan";

/** "Which bus do I take?": dorm + program + year, then directions to the first class of every weekday. */
export default function PlannerPage() {
  const [p, update, loaded] = useProfile();
  const [today, setToday] = useState(-1);
  useEffect(() => setToday(todayIndex()), []);

  const dorm = dormOf(p);
  const ready = !!dorm && !!yearOf(p);
  const week = weekOf(p);
  const order = today >= 0 ? [today, ...DAYS.keys()].filter((v, k, a) => a.indexOf(v) === k) : [...DAYS.keys()];

  return (
    <>
      <h1>ตารางเดินทางทั้งสัปดาห์</h1>
      <p className="lead">เลือกหอ พิมพ์สาขาและชั้นปี แล้วดูว่าแต่ละวันต้องออกจากหอกี่โมง ขึ้นสายไหน และถึงห้องเรียนกี่โมง เว็บจำค่าไว้ในเครื่องนี้เท่านั้น</p>
      {loaded && (ready ? (
        <details className="card setup-toggle">
          <summary>เปลี่ยนหอ สาขา หรือชั้นปี</summary>
          <ProfileForm p={p} update={update} />
        </details>
      ) : <ProfileForm p={p} update={update} />)}
      {loaded && ready && <CourseList p={p} update={update} />}

      {!ready && (
        <div className="card planner-empty">
          <b>เริ่มจากเลือกหอ แล้วพิมพ์สาขาและชั้นปีด้านบน</b>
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
                onPick={(k) => update({ picks: { ...p.picks, [d.day]: k } })}
                onSkip={(c) => update({ skip: [...(p.skip ?? []), c], picks: {} })} />
            );
          })}
        </div>
      )}

      <p className="muted small planner-note">
        เวลาเป็นเวลาในตาราง (รถวิ่ง 40 กม./ชม. จอดป้ายละ 15 วินาที) และรถจะไม่ออกจากป้ายก่อนเวลา ·
        แนะนำให้ถึงป้ายก่อนรถ {PLANNER.rules.early} นาที และเผื่อเวลาเดินจากป้ายเข้าตึกและขึ้นห้องประมาณ {PLANNER.rules.walk_in} นาที ·
        ตารางรถวางไว้สำหรับคาบแรกตามตารางเรียนของสาขา ถ้าเอาวิชาออกแล้วคาบแรกเปลี่ยน อาจไม่มีรถที่จัดไว้ให้ (ต้นแบบจากโครงงาน)
      </p>
    </>
  );
}
