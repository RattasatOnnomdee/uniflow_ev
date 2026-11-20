"use client";
import { useEffect, useState } from "react";
import { DAYS } from "@/lib/data";

/** Chosen weekday, remembered across pages (per browser only). */
export function useDay(): [number, (d: number) => void] {
  const [day, setDay] = useState(0);
  useEffect(() => {
    try {
      const v = Number(localStorage.getItem("uniflow-day"));
      if (v >= 0 && v < DAYS.length) setDay(v);
    } catch {}
  }, []);
  const set = (d: number) => {
    setDay(d);
    try {
      localStorage.setItem("uniflow-day", String(d));
    } catch {}
  };
  return [day, set];
}

export function DayTabs({ day, onChange }: { day: number; onChange: (d: number) => void }) {
  return (
    <div className="tabs no-print" role="tablist">
      {DAYS.map((d, i) => (
        <button key={d.day} role="tab" aria-selected={i === day} className={i === day ? "on" : ""} onClick={() => onChange(i)}>
          {d.day}
        </button>
      ))}
    </div>
  );
}

export function Badge({ code, color, big }: { code: string; color: string; big?: boolean }) {
  return (
    <span className={big ? "badge big" : "badge"} style={{ background: color }}>
      {code}
    </span>
  );
}

/** Banner on the staff and research pages, so a student who lands there knows where to go. */
export function StaffNote({ who }: { who: "เจ้าหน้าที่" | "กรรมการและผู้สนใจผลวิจัย" }) {
  return (
    <div className="staff-note no-print">
      หน้านี้สำหรับ{who} · นักศึกษาดูรถของตัวเองได้ที่ <a href="/">หน้าแรก</a>
    </div>
  );
}
