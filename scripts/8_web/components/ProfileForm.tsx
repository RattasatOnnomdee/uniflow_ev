"use client";
import { useMemo } from "react";
import { DAYS, hhmm, stopName } from "@/lib/data";
import { PLANNER, type Dorm } from "@/lib/planner";
import { type Profile, coursesOf, programHits, programOf, yearOf } from "@/lib/profile";

/** Dorm (picked from the list) + program and year (typed, with suggestions): all a student has to
 * tell the site. */
export default function ProfileForm({ p, update }: { p: Profile; update: (u: Partial<Profile>) => void }) {
  const zones = useMemo(() => {
    const m = new Map<string, Dorm[]>();
    PLANNER.dorms.forEach((d) => m.set(d.zone, [...(m.get(d.zone) ?? []), d]));
    return [...m.entries()];
  }, []);
  const prog = programOf(p.program);
  const hits = programHits(p.program);
  const year = yearOf(p);

  let progHint = "";
  if (p.program.trim() && !prog) {
    progHint = hits.length > 1
      ? `ระบุให้ชัดขึ้น: ${hits.map((h) => h.name).join(" หรือ ")}`
      : `ยังไม่มีตารางเรียนของสาขานี้ (มี ${PLANNER.programs.length} สาขาของคณะวิทยาศาสตร์และเทคโนโลยี เลือกจากรายการได้)`;
  }
  let yearHint = "";
  if (prog && p.year.trim() && !year) yearHint = `${prog.name} มีตารางปี ${prog.years.join(", ")}`;

  return (
    <div className="controls card planner-controls">
      <label>
        หอ
        <select value={p.dorm} onChange={(e) => update({ dorm: e.target.value })}>
          <option value="">เลือกหอ</option>
          {zones.map(([z, ds]) => (
            <optgroup key={z} label={z}>
              {ds.map((d) => <option key={d.id} value={d.id}>{d.id} · รอที่ป้าย{stopName(d.home)}</option>)}
            </optgroup>
          ))}
        </select>
      </label>
      <label className="grow">
        สาขา
        <input type="text" list="program-list" value={p.program} placeholder="พิมพ์ชื่อสาขา เช่น เคมี"
          autoComplete="off" onChange={(e) => update({ program: e.target.value, picks: {} })} />
        <datalist id="program-list">
          {PLANNER.programs.map((x) => <option key={x.name} value={x.name} />)}
        </datalist>
        {progHint && <small className="field-hint">{progHint}</small>}
        {prog && prog.name !== p.program.trim() && <small className="field-ok">✓ {prog.name}</small>}
      </label>
      <label className="year-field">
        ชั้นปี
        <input type="text" inputMode="numeric" value={p.year} placeholder="เช่น 2" maxLength={6}
          onChange={(e) => update({ year: e.target.value, picks: {} })} />
        {yearHint && <small className="field-hint">{yearHint}</small>}
      </label>
    </div>
  );
}

const ABBR: Record<string, string> = { "จันทร์": "จ.", "อังคาร": "อ.", "พุธ": "พ.", "พฤหัสบดี": "พฤ.", "ศุกร์": "ศ." };

/** "Courses I take this term": everything of the program + year is ticked; untick a course the
 * student does not take and their first class of that day moves to the next course they do take. */
export function CourseList({ p, update }: { p: Profile; update: (u: Partial<Profile>) => void }) {
  const courses = coursesOf(p);
  const skip = new Set(p.skip ?? []);
  if (!courses.length) return null;
  const order = DAYS.map((d) => d.day);
  const toggle = (c: string) => {
    const next = new Set(skip);
    if (next.has(c)) next.delete(c); else next.add(c);
    update({ skip: [...next], picks: {} });
  };
  return (
    <details className="card course-list">
      <summary>
        วิชาที่เรียนเทอมนี้ <span className="muted">· {courses.length - skip.size} จาก {courses.length} วิชา</span>
        {skip.size > 0 && <span className="tag">เอาออก {skip.size}</span>}
      </summary>
      <p className="muted small">เอาเครื่องหมายออกจากวิชาที่ไม่ได้ลง คาบแรกของวันนั้นจะเลื่อนไปเป็นวิชาถัดไปที่เรียนจริง</p>
      <div className="course-grid">
        {courses.map((c) => (
          <label key={c.course} className={"course" + (skip.has(c.course) ? " off" : "")}>
            <input type="checkbox" checked={!skip.has(c.course)} onChange={() => toggle(c.course)} />
            <span>
              <b>{c.course}</b>
              <small>
                {[...c.meets].sort((a, b) => order.indexOf(a.day) - order.indexOf(b.day) || a.start - b.start)
                  .map((m) => `${ABBR[m.day] ?? m.day} ${hhmm(m.start)}`).filter((v, i, a) => a.indexOf(v) === i).join(" · ")}
              </small>
            </span>
          </label>
        ))}
      </div>
    </details>
  );
}
