// Bus map (/map): road shapes, projection, and where each bus is at a given minute.
// map.json and replay/*.json come from export_web.py (export_map, export_replay) and are fetched
// at run time (they are larger than the other data files).
import { STOPS, type Day } from "@/lib/data";

export type MapData = { legs: Record<string, [number, number][]>; roads: [number, number][][] };
export type ReplayTrip = {
  route: string; path: string[]; arrive: number[]; leave: number[]; end: number;
  on: number[]; off: number[]; load: number[];
};
/** [stop, reaches the stop, boards (null = never), deadline, late] */
export type ReplayStudent = [string, number, number | null, number, boolean];
export type Replay = {
  method: "new" | "old"; day: string; seed: number; t0: number; t1: number;
  riders: number; late: number; no_route: number; buses: number; wait_min: number; ride_min: number;
  trips: ReplayTrip[]; students: ReplayStudent[];
};

export const W = 820, H = 600;
const PAD = 20;
const K = Math.cos((14.07 * Math.PI) / 180);

/** Projection fitted to the stops that the legs use. */
export function makeProjection(map: MapData) {
  const ids = new Set<string>();
  Object.keys(map.legs).forEach((k) => k.split("|").forEach((s) => ids.add(s)));
  const pts = [...ids].filter((s) => STOPS[s]).map((s) => [STOPS[s].lon * K, STOPS[s].lat]);
  const minX = Math.min(...pts.map((p) => p[0])), maxX = Math.max(...pts.map((p) => p[0]));
  const minY = Math.min(...pts.map((p) => p[1])), maxY = Math.max(...pts.map((p) => p[1]));
  const s = Math.min((W - 2 * PAD) / (maxX - minX), (H - 2 * PAD) / (maxY - minY));
  const ox = (W - (maxX - minX) * s) / 2, oy = (H - (maxY - minY) * s) / 2;
  const xy = (lon: number, lat: number): [number, number] => [ox + (lon * K - minX) * s, H - (oy + (lat - minY) * s)];
  return { xy, stop: (id: string) => xy(STOPS[id].lon, STOPS[id].lat) };
}
export type Projection = ReturnType<typeof makeProjection>;

/** Leg shapes in screen space with cumulative length, to place a bus at a fraction of a leg. */
export class Legs {
  private cache = new Map<string, { pts: [number, number][]; cum: number[] }>();
  constructor(private map: MapData, private proj: Projection) {}
  get(a: string, b: string) {
    const key = `${a}|${b}`;
    let g = this.cache.get(key);
    if (!g) {
      const raw = this.map.legs[key];
      const pts = raw ? raw.map(([lon, lat]) => this.proj.xy(lon, lat)) : [this.proj.stop(a), this.proj.stop(b)];
      const cum = [0];
      for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
      g = { pts, cum };
      this.cache.set(key, g);
    }
    return g;
  }
  d(a: string, b: string) {
    return "M" + this.get(a, b).pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("L");
  }
  at(a: string, b: string, f: number): [number, number] {
    const { pts, cum } = this.get(a, b);
    const target = Math.max(0, Math.min(1, f)) * cum[cum.length - 1];
    let i = 1;
    while (i < cum.length - 1 && cum[i] < target) i++;
    const seg = cum[i] - cum[i - 1] || 1;
    const u = (target - cum[i - 1]) / seg;
    return [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u];
  }
}

export function routeD(legs: Legs, path: string[]) {
  return path.map((s, i) => legs.d(s, path[(i + 1) % path.length])).join("");
}

/** Where a bus is: at a stop (index) or on the leg after it, with progress f; null if not running. */
export type Where = { i: number; moving: boolean; f: number };

/** Timetable trip (day file): times[i] is when it is due at path[i]; times[n] back at the start. */
export function whereScheduled(times: number[], t: number): Where | null {
  const n = times.length - 1;
  if (t < times[0] || t >= times[n]) return null;
  let i = 0;
  while (i < n - 1 && times[i + 1] <= t) i++;
  return { i, moving: true, f: (t - times[i]) / (times[i + 1] - times[i] || 1) };
}

/** Simulated trip: arrives / leaves each stop, then drives back to the start (end). */
export function whereReplay(tr: ReplayTrip, t: number): Where | null {
  const n = tr.path.length;
  if (t < tr.arrive[0] || t >= tr.end) return null;
  for (let i = 0; i < n; i++) {
    if (t < tr.leave[i]) return { i, moving: false, f: 0 };
    const next = i + 1 < n ? tr.arrive[i + 1] : tr.end;
    if (t < next) return { i, moving: true, f: (t - tr.leave[i]) / (next - tr.leave[i] || 1) };
  }
  return null;
}

export function position(legs: Legs, proj: Projection, path: string[], w: Where): [number, number] {
  if (!w.moving) return proj.stop(path[w.i]);
  return legs.at(path[w.i], path[(w.i + 1) % path.length], w.f);
}

/** The scheduled day: which route each timetable trip belongs to, ready to draw. */
export function scheduledBuses(day: Day, legs: Legs, proj: Projection, t: number) {
  const out: { key: number; x: number; y: number; code: string; short: string; color: string; bus: number; route: string }[] = [];
  for (const tr of day.trips) {
    const r = day.routes.find((x) => x.id === tr.route)!;
    const w = whereScheduled(tr.times, t);
    if (!w) continue;
    const [x, y] = position(legs, proj, r.path, w);
    out.push({ key: tr.id, x, y, code: r.code, short: r.short.split("+")[0], color: r.color, bus: tr.bus, route: r.label });
  }
  return out;
}
