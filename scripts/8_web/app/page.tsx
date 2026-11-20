"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { DAYS, callsAt, hhmm, stopName } from "@/lib/data";
import { dormOf, programOf, todayIndex, useProfile, weekOf, yearOf } from "@/lib/profile";
import { Badge } from "@/components/ui";
import ProfileForm from "@/components/ProfileForm";
import { DayCard } from "@/components/DayPlan";

/** Home for students: set dorm + program + year once, then see the next trip to class and the next
 * buses at their own stop. */
export default function Home() {
  const [p, update, loaded] = useProfile();
  const [now, setNow] = useState<{ day: number; min: number } | null>(null);
  const [edit, setEdit] = useState(false);
  useEffect(() => {
    const tick = () => { const d = new Date(); setNow({ day: todayIndex(), min: d.getHours() * 60 + d.getMinutes() }); };
    tick();
    const id = setInterval(tick, 30000);
    return () => clearInterval(id);
  }, []);

  const dorm = dormOf(p);
  const year = yearOf(p);
  const ready = !!dorm && !!year;
  const week = ready ? weekOf(p) : {};
  // a first-time visitor keeps the form open until they press "done", not as soon as one day is set
  useEffect(() => { if (loaded && !(dormOf(p) && yearOf(p))) setEdit(true); }, [loaded]); // eslint-disable-line react-hooks/exhaustive-deps

  // the next class day: today if its first class has not started yet, else the next weekday with class
  let show = -1;
  if (ready && now) {
    for (let k = 0; k < 7 && show < 0; k++) {
      const i = ((now.day < 0 ? 0 : now.day) + k) % 5;
      const opts = week[DAYS[i].day] ?? [];
      if (!opts.length) continue;
      if (k === 0 && now.day >= 0 && now.min >= Math.min(...opts.map((o) => o.start))) continue;
      show = i;
    }
  }
  const when = show < 0 || !now ? "" : show === now.day ? "วันนี้" : show === (now.day + 1) % 5 && now.day >= 0 && now.day < 4 ? "พรุ่งนี้" : `วัน${DAYS[show].day}`;

  const calls = ready && now && now.day >= 0 ? callsAt(DAYS[now.day], dorm!.home).filter((c) => c.time >= now.min - 0.01).slice(0, 4) : [];

  if (!loaded) return null;
  return (
    <>
      <section className="hero">
        <h1>รถ EV ไปคาบแรก</h1>
        <p className="lead">สำหรับนักศึกษาคณะวิทยาศาสตร์และเทคโนโลยีที่พักหอใน มธ. ศูนย์รังสิต บอกว่าต้องออกจากหอกี่โมง และขึ้นรถคันไหนให้ทันเรียน</p>
      </section>

      {(!ready || edit) && (
        <>
          {!ready && <div className="card planner-empty"><b>ตั้งค่าครั้งเดียว</b><p className="muted">เลือกหอ แล้วพิมพ์สาขาและชั้นปีของคุณ เว็บจะจำไว้ในเครื่องนี้เท่านั้น ครั้งหน้าเปิดมาก็เห็นรถของคุณเลย</p></div>}
          <ProfileForm p={p} update={update} />
          {ready && <button className="btn" onClick={() => setEdit(false)}>เสร็จแล้ว</button>}
        </>
      )}

      {ready && !edit && (
        <>
          <div className="home-me muted small">
            หอ {dorm!.id} · {programOf(p.program)?.name} ปี {year} · <button className="linkish" onClick={() => setEdit(true)}>เปลี่ยน</button>
          </div>
          <div className="home-grid">
            <div>
              <h2>เรียนครั้งถัดไป{when && `: ${when}`}</h2>
              {show >= 0 ? (
                <DayCard dayIndex={show} isToday={!!now && show === now.day} dorm={dorm!} opts={week[DAYS[show].day] ?? []}
                  pick={Math.min(p.picks[DAYS[show].day] ?? 0, Math.max((week[DAYS[show].day] ?? []).length - 1, 0))}
                  onPick={(k) => update({ picks: { ...p.picks, [DAYS[show].day]: k } })}
                  onSkip={(c) => update({ skip: [...(p.skip ?? []), c], picks: {} })} />
              ) : <div className="card muted">ไม่พบคาบเรียนในสัปดาห์นี้</div>}
              <Link href="/planner" className="btn home-more">ดูทั้งสัปดาห์</Link>
            </div>
            <div>
              <h2>รถที่ป้ายของฉัน</h2>
              <div className="card">
                <div className="home-stop">{stopName(dorm!.home)}</div>
                {now && now.day < 0 && <p className="muted">วันนี้วันหยุด ไม่มีรถรับส่งไปคาบแรก</p>}
                {now && now.day >= 0 && calls.length === 0 && <p className="muted">วันนี้ไม่มีรถผ่านป้ายนี้แล้ว รถรับส่งวิ่งเฉพาะช่วงเช้าก่อนคาบแรก</p>}
                {now && calls.map((c) => {
                  const m = Math.round(c.time - now.min);
                  return (
                    <div key={c.trip.id + "-" + c.pos} className="alt-row map-eta">
                      <span><Badge code={c.route.code} color={c.route.color} /> ไป {stopName(c.last)}</span>
                      <span><b>{m <= 0 ? "ถึงแล้ว" : `อีก ${m} นาที`}</b> <small>{hhmm(c.time)}</small></span>
                    </div>
                  );
                })}
                <Link href="/map" className="btn home-more">ดูบนแผนที่</Link>
              </div>
            </div>
          </div>
        </>
      )}

      <p className="muted small planner-note">
        เวลาในเว็บเป็นเวลาตามตาราง ไม่ใช่ตำแหน่งรถจริง · ครอบคลุมเฉพาะคาบแรกของวัน · ต้นแบบจากโครงงาน Uniflow EV
      </p>
    </>
  );
}
