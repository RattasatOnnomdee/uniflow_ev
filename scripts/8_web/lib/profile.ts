"use client";
// The student's own settings (dorm, program and year as typed, chosen sections), kept in this
// browser only and shared by every page: the planner, the home page, the map and the stop board.
import { useEffect, useState } from "react";
import { PLANNER, type ClassOpt, type Dorm } from "@/lib/planner";

export type Profile = {
  dorm: string;
  program: string;                  // as the student typed it; matched with programOf()
  year: string;                     // as typed
  picks: Record<string, number>;    // day -> chosen option when the first slot has several courses
  skip: string[];                   // course ids the student does not take this term (unticked)
};
const KEY = "uniflow-planner";
const EMPTY: Profile = { dorm: "", program: "", year: "", picks: {}, skip: [] };

const norm = (t: string) => t.toLowerCase().replace(/[\s()]/g, "");

/** The program a typed name means: an exact match, else the one program whose name contains it
 * (or contains its words), else undefined (unknown or more than one match). */
export function programOf(text: string) {
  const q = norm(text);
  if (!q) return undefined;
  const exact = PLANNER.programs.find((x) => norm(x.name) === q);
  if (exact) return exact;
  const hits = PLANNER.programs.filter((x) => norm(x.name).includes(q));
  return hits.length === 1 ? hits[0] : undefined;
}

/** Programs whose name contains the typed text (to say "did you mean ..."). */
export function programHits(text: string) {
  const q = norm(text);
  return q ? PLANNER.programs.filter((x) => norm(x.name).includes(q)) : [];
}

export function useProfile(): [Profile, (p: Partial<Profile>) => void, boolean] {
  const [p, setP] = useState<Profile>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    try {
      const v = JSON.parse(localStorage.getItem(KEY) || "null");
      if (v && typeof v === "object") setP({ ...EMPTY, ...v });
    } catch {}
    setLoaded(true);
  }, []);
  const update = (u: Partial<Profile>) => {
    setP((old) => {
      const next = { ...old, ...u };
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch {}
      return next;
    });
  };
  return [p, update, loaded];
}

export function dormOf(p: Profile): Dorm | undefined {
  return PLANNER.dorms.find((d) => d.id === p.dorm);
}

/** The typed year if the program has a timetable for it ("ปี 2", "2" -> "2"), else "". */
export function yearOf(p: Profile): string {
  const prog = programOf(p.program);
  const y = (/\d+/.exec(p.year) ?? [""])[0].replace(/^0+/, "");
  return prog?.years.includes(y) ? y : "";
}

/** Every class of each weekday of the student's program + year (planner.json keeps them all). */
function allOf(p: Profile): Record<string, ClassOpt[]> {
  const prog = programOf(p.program);
  const y = yearOf(p);
  return prog && y ? PLANNER.classes[`${prog.name}|${y}`] ?? {} : {};
}

/** First-class options of each weekday: the earliest time slot among the courses the student takes
 * (several options when parallel sections start at the same time). */
export function weekOf(p: Profile): Record<string, ClassOpt[]> {
  const out: Record<string, ClassOpt[]> = {};
  const skip = new Set(p.skip ?? []);
  for (const [day, list] of Object.entries(allOf(p))) {
    const mine = list.filter((c) => !skip.has(c.course));
    if (!mine.length) continue;
    const first = Math.min(...mine.map((c) => c.start));
    out[day] = mine.filter((c) => c.start === first);
  }
  return out;
}

export type Course = { course: string; meets: { day: string; start: number; building: string }[] };

/** The courses of the student's program + year, with when they meet (for the "courses I take" list). */
export function coursesOf(p: Profile): Course[] {
  const m = new Map<string, Course>();
  for (const [day, list] of Object.entries(allOf(p))) {
    for (const c of list) {
      const e = m.get(c.course) ?? { course: c.course, meets: [] };
      e.meets.push({ day, start: c.start, building: c.building });
      m.set(c.course, e);
    }
  }
  return [...m.values()].sort((a, b) => a.course.localeCompare(b.course));
}

/** Weekday index 0-4 (Mon-Fri) of today, or -1 at the weekend. */
export function todayIndex(): number {
  const wd = new Date().getDay();
  return wd >= 1 && wd <= 5 ? wd - 1 : -1;
}
