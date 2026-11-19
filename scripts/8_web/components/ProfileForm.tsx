"use client";
import { useMemo } from "react";
import { stopName } from "@/lib/data";
import { PLANNER, type Dorm } from "@/lib/planner";
import { type Profile, yearOf } from "@/lib/profile";

/** Dorm + program + year: the only things a student has to tell the site. */
export default function ProfileForm({ p, update }: { p: Profile; update: (u: Partial<Profile>) => void }) {
  const prog = PLANNER.programs.find((x) => x.name === p.program);
  const year = yearOf(p);
  const zones = useMemo(() => {
    const m = new Map<string, Dorm[]>();
    PLANNER.dorms.forEach((d) => m.set(d.zone, [...(m.get(d.zone) ?? []), d]));
    return [...m.entries()];
  }, []);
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
        <select value={p.program} onChange={(e) => update({ program: e.target.value, picks: {} })}>
          <option value="">เลือกสาขา</option>
          {PLANNER.programs.map((x) => <option key={x.name} value={x.name}>{x.name}</option>)}
        </select>
      </label>
      <label>
        ชั้นปี
        <select value={year} onChange={(e) => update({ year: e.target.value, picks: {} })} disabled={!prog}>
          <option value="">ปี</option>
          {prog?.years.map((y) => <option key={y} value={y}>ปี {y}</option>)}
        </select>
      </label>
    </div>
  );
}
