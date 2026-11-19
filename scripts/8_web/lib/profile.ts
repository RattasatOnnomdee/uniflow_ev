"use client";
// The student's own settings (dorm, program, year, chosen sections), kept in this browser only and
// shared by every page: the planner, the home page, the map and the stop board.
import { useEffect, useState } from "react";
import { PLANNER, type Dorm } from "@/lib/planner";

export type Profile = { dorm: string; program: string; year: string; picks: Record<string, number> };
const KEY = "uniflow-planner";
const EMPTY: Profile = { dorm: "", program: "", year: "", picks: {} };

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

/** Valid year of the chosen program, or "" (a saved year may not exist for a new program). */
export function yearOf(p: Profile): string {
  const prog = PLANNER.programs.find((x) => x.name === p.program);
  return prog?.years.includes(p.year) ? p.year : "";
}

/** Weekday index 0-4 (Mon-Fri) of today, or -1 at the weekend. */
export function todayIndex(): number {
  const wd = new Date().getDay();
  return wd >= 1 && wd <= 5 ? wd - 1 : -1;
}
