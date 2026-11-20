// Trip planner: which bus a student takes to the first class of a day.
// Data from scripts/8_web/export_web.py (export_planner); trips from the day files in lib/data.ts.
import planner from "@/public/data/planner.json";
import { type Day, type Route, type Trip, routeOf } from "@/lib/data";

export type ClassOpt = { course: string; start: number; end: number; building: string };
export type Dorm = { id: string; zone: string; home: string; alt: string };
export type Access = {
  walk_km: number; walk: boolean; walk_min: number;
  board: { stop: string; walk: number }[];
  alight: Record<string, number>;
};
export type PlannerData = {
  programs: { name: string; years: string[] }[];
  classes: Record<string, Record<string, ClassOpt[]>>;
  dorms: Dorm[];
  access: Record<string, Access>;
  buildings: Record<string, string>;   // class building -> its stop
  walk_in: Record<string, number>;     // class building -> minutes from its stop into the classroom
  rules: { margin: number; early: number; buffer: number; cap: number; walk_in: number };
  pending: string[];
};

export const PLANNER = planner as unknown as PlannerData;

/** Minutes from the building's stop into the classroom (stairs, floors). */
export function walkInOf(building: string): number {
  return PLANNER.walk_in?.[building] ?? PLANNER.rules.walk_in ?? PLANNER.rules.margin;
}

export function accessOf(dorm: Dorm, building: string): Access | undefined {
  return PLANNER.access[`${dorm.home}|${dorm.alt}|${building}`];
}

/** One way to reach class with one trip. Times in minutes after midnight. */
export type Plan = {
  trip: Trip; route: Route;
  board: string; boardTime: number; accessWalk: number;
  alight: string; alightTime: number; egressWalk: number;
  arrive: number;   // at the class building's stop
  room: number;     // in the classroom: arrive + the building's walk-in minutes
  leave: number;    // leave the dorm: at the stop `early` minutes before the bus + walk to the stop
  riders: number;   // students expected to board at this stop (mean of the test runs)
  safe: boolean;    // in the room at least `buffer` minutes before class starts
};

/** Every trip that gets the student into the classroom by the start of class (the stop by
 * start - walkIn; with the default 5 minutes this is the simulator's 5-minute margin), from the dorm's own
 * stop, the stop across the road or a stop within walking distance (as in the simulator). A trip
 * reachable from several stops is kept once, from the stop that lets the student leave latest.
 * Sorted by the time to leave the dorm. */
export function plansFor(day: Day, acc: Access, start: number, walkIn: number): Plan[] {
  const { early, buffer } = PLANNER.rules;
  const deadline = start - walkIn;
  const byTrip = new Map<number, Plan>();
  for (const b of acc.board) {
    const out: Plan[] = [];
    for (const t of day.trips) {
      const r = routeOf(day, t.route);
      r.path.forEach((s, i) => {
        if (s !== b.stop) return;
        let best: { j: number; arrive: number } | null = null;
        for (let j = i + 1; j < r.path.length; j++) {
          const w = acc.alight[r.path[j]];
          if (w === undefined || r.path[j] === b.stop) continue;
          const arrive = t.times[j] + w;
          if (!best || arrive < best.arrive) best = { j, arrive };
        }
        if (!best || best.arrive > deadline) return;
        out.push({
          trip: t, route: r, board: b.stop, boardTime: t.times[i], accessWalk: b.walk,
          alight: r.path[best.j], alightTime: t.times[best.j], egressWalk: acc.alight[r.path[best.j]],
          arrive: best.arrive, room: best.arrive + walkIn, leave: t.times[i] - early - b.walk, riders: t.riders[i] ?? 0,
          safe: best.arrive <= deadline - buffer,
        });
      });
    }
    for (const p of out) {
      const old = byTrip.get(p.trip.id);
      if (!old || p.leave > old.leave + 0.01) byTrip.set(p.trip.id, p);
    }
  }
  return [...byTrip.values()].sort((a, b) => a.leave - b.leave);
}

/** A bus from another stop is shown as an option only if it lets the student leave at least this
 * many minutes later than the bus from the dorm's own stop. */
export const OTHER_STOP_GAIN = 10;

function latest(ps: Plan[]): Plan | undefined {
  return ps.reduce<Plan | undefined>((b, p) => (!b || p.leave > b.leave ? p : b), undefined);
}

/** The bus to take: from the dorm's own stop (or the one across the road) whenever one gets there
 * in time, as in the simulation the timetable was planned with (so the planned loads hold); the
 * latest such bus that keeps a safety margin. Also an earlier bus as backup, the last bus that
 * still makes it (risky), and a bus from a nearby stop if it lets the student leave much later. */
export function choose(plans: Plan[], acc: Access): { main?: Plan; backup?: Plan; last?: Plan; other?: Plan } {
  if (!plans.length) return {};
  const own = new Set(acc.board.slice(0, 2).filter((b) => b.walk < 3).map((b) => b.stop));
  const ownPlans = plans.filter((p) => own.has(p.board));
  const pool = ownPlans.length ? ownPlans : plans;
  const safe = pool.filter((p) => p.safe);
  const main = latest(safe.length ? safe : pool)!;
  const backup = latest(pool.filter((p) => p.boardTime < main.boardTime - 0.01));
  const later = pool.filter((p) => p.boardTime > main.boardTime + 0.01);
  const last = later.length ? later.reduce((b, p) => (p.boardTime > b.boardTime ? p : b)) : undefined;
  const o = latest(plans.filter((p) => p.safe && !own.has(p.board)));
  const other = o && o.leave - main.leave >= OTHER_STOP_GAIN ? o : undefined;
  return { main, backup, last, other };
}
