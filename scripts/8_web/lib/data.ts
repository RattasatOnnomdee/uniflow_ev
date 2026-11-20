// Data made by scripts/8_web/export_web.py (npm run data). Imported at build time, so the site needs no server data.
import meta from "@/public/data/meta.json";
import d0 from "@/public/data/day0.json";
import d1 from "@/public/data/day1.json";
import d2 from "@/public/data/day2.json";
import d3 from "@/public/data/day3.json";
import d4 from "@/public/data/day4.json";

export type Stop = { name: string; lat: number; lon: number };
export type Route = { id: string; code: string; short: string; color: string; path: string[]; km: number; old: boolean; label: string };
export type Trip = {
  id: number; route: string; code: string; depart: number;
  times: number[]; end: number; riders: number[]; bus: number;
};
export type Bus = { bus: number; trips: number[]; leave_depot: number; back_depot: number };
export type DayStats = {
  late_mean: number; riders: number; buses: number; buses_eval_max: number; km: number; deadhead_km: number;
};
export type Day = { day: string; run: number; routes: Route[]; trips: Trip[]; buses: Bus[]; stats: DayStats };
export type DaySummary = DayStats & { index: number; day: string; run: number; routes: number; trips: number };
export type Meta = {
  algo: string; depot: string; rule: string;
  stops: Record<string, Stop>; days: DaySummary[]; table1: Record<string, string>[];
  /** per day: students with a class that day, and how many are on time per method (mean of the test runs) */
  ontime?: { day: string; total: number; on_time: Record<string, number> }[];
  /** main results table in whole numbers (no km: the old timetable runs all day, the new one only before first classes) */
  summary?: { key: string; label: string; sub: string; values: Record<string, number> }[];
};

export const META = meta as unknown as Meta;
export const DAYS = [d0, d1, d2, d3, d4] as unknown as Day[];
export const STOPS = META.stops;

export const NO_PASSENGER = new Set(["Rest3", "Depot"]);

export function hhmm(min: number): string {
  const m = Math.round(min);
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

export function stopName(id: string): string {
  return STOPS[id]?.name ?? id;
}

export function routeOf(day: Day, id: string): Route {
  return day.routes.find((r) => r.id === id)!;
}

/** Every planned call at a stop on one day: the board of that stop. */
export type Call = { trip: Trip; route: Route; pos: number; time: number; riders: number; last: string };
export function callsAt(day: Day, stop: string): Call[] {
  const out: Call[] = [];
  for (const t of day.trips) {
    const r = routeOf(day, t.route);
    r.path.forEach((s, i) => {
      if (s !== stop || NO_PASSENGER.has(s)) return;
      const after = r.path.slice(i + 1).filter((x) => !NO_PASSENGER.has(x));
      if (after.length === 0) return; // last stop of the loop: the bus only goes back empty
      out.push({ trip: t, route: r, pos: i, time: t.times[i], riders: t.riders[i] ?? 0, last: after[after.length - 1] });
    });
  }
  return out.sort((a, b) => a.time - b.time);
}

/** Stops that have at least one call on a day (for the board's stop list). */
export function servedStops(day: Day): string[] {
  const seen = new Set<string>();
  for (const r of day.routes) r.path.slice(0, -1).forEach((s) => !NO_PASSENGER.has(s) && seen.add(s));
  return [...seen];
}
