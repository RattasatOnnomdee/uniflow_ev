"use client";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import { DAYS, NO_PASSENGER, callsAt, hhmm, servedStops, stopName, type Day } from "@/lib/data";
import { Badge, DayTabs, useDay } from "@/components/ui";
import { PLANNER } from "@/lib/planner";
import { dormOf, useProfile } from "@/lib/profile";
import {
  H, Legs, W, makeProjection, position, routeD, scheduledBuses, whereReplay,
  type MapData, type Projection, type Replay,
} from "@/lib/livemap";

type Mode = "schedule" | "replay";
type Method = "new" | "old";
const OLD_COLORS: Record<string, string> = { "1A": "#cf222e", "1B": "#9a6700", "2": "#116329", "3": "#6639ba", "5": "#0550ae" };

/** Names drawn on the map: the dorm stops and the class building stops (others: tap to see). */
const DORM_LABEL: Record<string, string> = { Dorm: "หอ B", Dorm_C1: "หอ C1", Dorm_C2: "หอ C2", Dorm_C5: "หอ C5", Dorm_C9: "หอ C9", Green: "หอ E/F/M" };
const LABELS: Record<string, string> = (() => {
  const out: Record<string, string> = { ...DORM_LABEL };
  for (const [b, s] of Object.entries(PLANNER.buildings)) out[s] = out[s] ? `${out[s]}/${b}` : `ตึก ${b}`;
  return out;
})();
const SPEEDS = [0.5, 1, 2, 5];   // simulated minutes per second

/** Bus map: "schedule" = where each bus should be now by the timetable; "replay" = one simulated
 * morning (the new timetable or the old timetable) with loads and students waiting at the stops. */
export default function MapPage() {
  const [di, setDi] = useDay();
  const day = DAYS[di];
  const [mode, setMode] = useState<Mode>("schedule");
  const [method, setMethod] = useState<Method>("new");
  const [map, setMap] = useState<MapData | null>(null);
  const [replays, setReplays] = useState<Record<string, Replay>>({});
  const [t, setT] = useState(8 * 60);
  const [follow, setFollow] = useState(true);   // schedule mode: follow the clock
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [stop, setStop] = useState<string>("Dorm");
  const [profile, , loaded] = useProfile();
  const myStop = dormOf(profile)?.home;
  useEffect(() => {   // start at the student's own stop; "?view=compare" opens the comparison with the old system
    if (loaded && myStop) setStop(myStop);
    if (new URLSearchParams(window.location.search).get("view") === "compare") { setMode("replay"); setFollow(false); }
  }, [loaded, myStop]);

  useEffect(() => {
    fetch("/data/map.json").then((r) => r.json()).then(setMap).catch(() => setMap(null));
  }, []);
  const rkey = `${method}_${di}`;
  useEffect(() => {
    if (mode !== "replay") return;
    for (const m of ["new", "old"] as Method[]) {
      const k = `${m}_${di}`;
      if (replays[k]) continue;
      fetch(`/data/replay/${k}.json`).then((r) => r.json()).then((d: Replay) => setReplays((o) => ({ ...o, [k]: d })));
    }
  }, [mode, di, replays]);
  const rep = replays[rkey];

  // clock: follow real time in schedule mode, play the replay otherwise
  useEffect(() => {
    if (mode !== "schedule" || !follow) return;
    const tick = () => { const d = new Date(); setT(d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60); };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [mode, follow]);
  const last = useRef<number | null>(null);
  useEffect(() => {
    if (mode !== "replay" || !playing || !rep) return;
    let raf = 0;
    const step = (now: number) => {
      const dt = last.current === null ? 0 : (now - last.current) / 1000;
      last.current = now;
      setT((v) => {
        const nv = v + dt * speed;
        if (nv >= rep.t1) { setPlaying(false); return rep.t1; }
        return nv;
      });
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => { cancelAnimationFrame(raf); last.current = null; };
  }, [mode, playing, speed, rep]);
  useEffect(() => {   // entering replay or changing day: start at the beginning of the morning
    if (mode === "replay" && rep && (t < rep.t0 || t > rep.t1)) setT(rep.t0);
  }, [mode, rep]); // eslint-disable-line react-hooks/exhaustive-deps

  const proj = useMemo(() => (map ? makeProjection(map) : null), [map]);
  const legs = useMemo(() => (map && proj ? new Legs(map, proj) : null), [map, proj]);

  const range = mode === "replay" && rep ? [rep.t0, rep.t1] : [6 * 60 + 30, 17 * 60];
  return (
    <>
      <h1>แผนที่รถ</h1>
      <div className="tabs" role="tablist">
        <button className={mode === "schedule" ? "on" : ""} onClick={() => { setMode("schedule"); setPlaying(false); setFollow(true); }}>รถตอนนี้</button>
        <button className={mode === "replay" ? "on" : ""} onClick={() => { setMode("replay"); setFollow(false); }}>ดูเช้าจำลอง (เทียบระบบเดิม)</button>
      </div>
      <p className="muted small map-note">
        {mode === "schedule"
          ? "ตำแหน่งรถคำนวณจากตารางเดินรถ ไม่ใช่ GPS: บอกว่ารถควรอยู่ตรงไหนถ้าวิ่งตรงเวลา กดจุดป้ายเพื่อดูว่ารถคันถัดไปมาเมื่อไร"
          : "ภาพจำลองเช้าหนึ่งวัน: ถ้านักศึกษาทุกคนเดินทางตามตารางเรียน จะมีคนรอที่ป้ายและคนในรถเท่าไร เทียบตารางใหม่กับระบบเดิมได้ (ข้อมูลจากแบบจำลองของโครงงาน)"}
      </p>
      <DayTabs day={di} onChange={setDi} />

      <div className="controls card">
        {mode === "replay" && (
          <div className="tabs small-tabs" role="tablist" style={{ margin: 0 }}>
            <button className={method === "new" ? "on" : ""} onClick={() => setMethod("new")}>ตารางใหม่</button>
            <button className={method === "old" ? "on" : ""} onClick={() => setMethod("old")}>ระบบเดิม</button>
          </div>
        )}
        {mode === "replay" && (
          <>
            <button className="btn" onClick={() => setPlaying((p) => !p)} disabled={!rep}>{playing ? "หยุด" : "เล่น"}</button>
            <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label="ความเร็ว">
              {SPEEDS.map((s) => <option key={s} value={s}>{s * 60}x</option>)}
            </select>
          </>
        )}
        <label className="grow">
          เวลา <b className="clock">{hhmm(t)}</b>
          <input type="range" min={range[0]} max={range[1]} step={0.25} value={Math.min(Math.max(t, range[0]), range[1])}
            onChange={(e) => { setT(Number(e.target.value)); setFollow(false); }} />
        </label>
        {mode === "schedule" && !follow && <button className="btn" onClick={() => setFollow(true)}>เวลาตอนนี้</button>}
      </div>

      <div className="split map-split">
        <div className="card map-card">
          {!map || !proj || !legs ? <div className="muted">กำลังโหลดแผนที่…</div> : (
            <svg viewBox={`0 0 ${W} ${H}`} className="livemap" role="img" aria-label={`แผนที่รถวัน${day.day} เวลา ${hhmm(t)}`}>
              <Roads map={map} proj={proj} />
              {mode === "schedule"
                ? <ScheduleLayer day={day} legs={legs} proj={proj} t={t} stop={stop} onStop={setStop} myStop={myStop} />
                : rep && <ReplayLayer rep={rep} day={day} legs={legs} proj={proj} t={t} stop={stop} onStop={setStop} myStop={myStop} />}
            </svg>
          )}
        </div>
        <div className="side">
          {mode === "schedule"
            ? <ScheduleSide day={day} t={t} stop={stop} onStop={setStop} onJump={(v) => { setT(v); setFollow(false); }} />
            : rep ? <ReplaySide rep={rep} other={replays[`${method === "new" ? "old" : "new"}_${di}`]} day={day} t={t} stop={stop} /> : <div className="card muted">กำลังโหลด…</div>}
        </div>
      </div>
    </>
  );
}

const Roads = memo(function Roads({ map, proj }: { map: MapData; proj: Projection }) {
  const d = useMemo(() => map.roads.map((r) => "M" + r.map(([lon, lat]) => proj.xy(lon, lat).map((v) => v.toFixed(1)).join(",")).join("L")).join(""), [map, proj]);
  return <path d={d} className="map-road" />;
});

function StopDots({ ids, proj, stop, onStop, waiting, myStop, info }: {
  ids: string[]; proj: Projection; stop: string; onStop: (s: string) => void; waiting?: Record<string, number>;
  myStop?: string; info?: string;
}) {
  const sel = ids.includes(stop) ? proj.stop(stop) : null;
  return (
    <g>
      {ids.map((s) => {
        const [x, y] = proj.stop(s);
        const n = waiting?.[s] ?? 0;
        return (
          <g key={s} className="map-stop" onClick={() => onStop(s)}>
            <title>{stopName(s)}{waiting ? ` · รอ ${n} คน` : ""}</title>
            <circle cx={x} cy={y} r={12} className="map-hit" />
            {n > 0 && <circle cx={x} cy={y} r={4 + Math.sqrt(n) * 2.2} className="map-wait" />}
            <circle cx={x} cy={y} r={s === stop ? 6 : s === myStop ? 5 : 3.5} className={"map-stop-dot" + (s === stop ? " on" : s === myStop ? " mine" : "")} />
            {n >= 5 && <text x={x + 8} y={y + 14} className="map-wait-label">รอ {n}</text>}
          </g>
        );
      })}
      {ids.filter((s) => LABELS[s] || s === myStop).map((s) => {
        const [x, y] = proj.stop(s);
        return <text key={s} x={x + 8} y={y - 6} className={"map-label" + (s === myStop ? " mine" : "")}>{s === myStop ? `ป้ายของฉัน · ${LABELS[s] ?? stopName(s)}` : LABELS[s]}</text>;
      })}
      {sel && <Callout x={sel[0]} y={sel[1]} title={stopName(stop)} line={info} />}
    </g>
  );
}

/** Name and next bus of the tapped stop, drawn next to it (works without hover on phones). */
function Callout({ x, y, title, line }: { x: number; y: number; title: string; line?: string }) {
  const w = Math.max(title.length, (line ?? "").length) * 7.2 + 20;
  const left = x + 14 + w > W ? x - 14 - w : x + 14;
  const top = Math.max(4, Math.min(H - 52, y - 46));
  return (
    <g className="map-callout" pointerEvents="none">
      <rect x={left} y={top} width={w} height={line ? 44 : 26} rx={8} />
      <text x={left + 10} y={top + 17} className="map-callout-title">{title}</text>
      {line && <text x={left + 10} y={top + 35} className="map-callout-line">{line}</text>}
    </g>
  );
}

function BusDot({ x, y, color, label, fill }: { x: number; y: number; color: string; label: string; fill?: string }) {
  return (
    <g className="map-bus" transform={`translate(${x.toFixed(1)},${y.toFixed(1)})`}>
      <circle r={10} fill={fill ?? color} stroke={color} strokeWidth={3} />
      <text textAnchor="middle" dominantBaseline="central" className="map-bus-label" fill={fill ? "#10161d" : "#ffffff"}>{label}</text>
    </g>
  );
}

function ScheduleLayer({ day, legs, proj, t, stop, onStop, myStop }: { day: Day; legs: Legs; proj: Projection; t: number; stop: string; onStop: (s: string) => void; myStop?: string }) {
  const ids = useMemo(() => servedStops(day), [day]);
  const buses = scheduledBuses(day, legs, proj, t);
  const serves = (path: string[]) => path.slice(0, -1).includes(stop);
  const next = useMemo(() => callsAt(day, stop), [day, stop]).find((c) => c.time >= t - 0.01);
  const info = next ? `รถคันถัดไป ${next.route.code} อีก ${Math.max(0, Math.round(next.time - t))} นาที (${hhmm(next.time)})` : "หลังเวลานี้ไม่มีรถผ่านป้ายนี้แล้ว";
  return (
    <>
      {day.routes.map((r) => <path key={r.id} d={routeD(legs, r.path)} className={"map-route" + (serves(r.path) ? " hl" : "")} stroke={r.color} />)}
      <StopDots ids={ids} proj={proj} stop={stop} onStop={onStop} myStop={myStop} info={info} />
      {buses.map((b) => <BusDot key={b.key} x={b.x} y={b.y} color={b.color} label={b.short} />)}
    </>
  );
}

function loadColor(load: number) {
  const f = load / 30;
  return f >= 0.85 ? "#e5534b" : f >= 0.5 ? "#ffb000" : "#3fb68b";
}

function replayColor(rep: Replay, day: Day, route: string) {
  return rep.method === "old" ? OLD_COLORS[route] ?? "#57606a" : day.routes.find((r) => r.id === route)?.color ?? "#57606a";
}

function waitingAt(rep: Replay, t: number) {
  const w: Record<string, number> = {};
  for (const [s, at, board] of rep.students) if (at <= t && (board === null || t < board)) w[s] = (w[s] ?? 0) + 1;
  return w;
}

function ReplayLayer({ rep, day, legs, proj, t, stop, onStop, myStop }: { rep: Replay; day: Day; legs: Legs; proj: Projection; t: number; stop: string; onStop: (s: string) => void; myStop?: string }) {
  const routes = useMemo(() => {
    const m = new Map<string, string[]>();
    rep.trips.forEach((tr) => m.set(tr.route, tr.path));
    return [...m.entries()];
  }, [rep]);
  const ids = useMemo(() => [...new Set(routes.flatMap(([, p]) => p))].filter((s) => !NO_PASSENGER.has(s)), [routes]);
  const waiting = waitingAt(rep, t);
  return (
    <>
      {routes.map(([id, p]) => <path key={id} d={routeD(legs, p)} className="map-route" stroke={replayColor(rep, day, id)} />)}
      <StopDots ids={ids} proj={proj} stop={stop} onStop={onStop} waiting={waiting} myStop={myStop} info={`รอที่ป้าย ${waiting[stop] ?? 0} คน`} />
      {rep.trips.map((tr, k) => {
        const w = whereReplay(tr, t);
        if (!w) return null;
        const [x, y] = position(legs, proj, tr.path, w);
        const load = tr.load[w.i];
        return <BusDot key={k} x={x} y={y} color={replayColor(rep, day, tr.route)} fill={loadColor(load)} label={String(load)} />;
      })}
    </>
  );
}

function ScheduleSide({ day, t, stop, onStop, onJump }: { day: Day; t: number; stop: string; onStop: (s: string) => void; onJump: (t: number) => void }) {
  const stops = useMemo(() => servedStops(day).sort((a, b) => stopName(a).localeCompare(stopName(b), "th")), [day]);
  const calls = useMemo(() => callsAt(day, stop), [day, stop]);
  const next = calls.filter((c) => c.time >= t - 0.01).slice(0, 6);
  const onRoad = day.trips.filter((tr) => t >= tr.times[0] && t < tr.times[tr.times.length - 1]).length;
  const busiest = useMemo(() => {   // the minute with the most trips on the road, to jump to
    let best = [0, 8 * 60];
    for (let m = 6 * 60; m < 17 * 60; m += 5) {
      const n = day.trips.filter((tr) => m >= tr.times[0] && m < tr.times[tr.times.length - 1]).length;
      if (n > best[0]) best = [n, m];
    }
    return best[1];
  }, [day]);
  return (
    <>
      {onRoad === 0 && (
        <div className="card map-off">
          <span className="muted">ตอนนี้ไม่มีรถตามตาราง (เดินรถเฉพาะช่วงเช้าก่อนคาบแรก)</span>
          <button className="btn" onClick={() => onJump(busiest)}>ดูช่วงรถเยอะสุด {hhmm(busiest)}</button>
        </div>
      )}
      <div className="card">
        <div className="stat-row"><span>รถที่ควรวิ่งอยู่ตอนนี้</span><b>{onRoad} เที่ยว</b></div>
        <div className="stat-row"><span>รถเที่ยวแรก / สุดท้าย</span><b>{hhmm(day.trips[0]?.depart ?? 0)} / {hhmm(Math.max(...day.trips.map((x) => x.depart)))}</b></div>
      </div>
      <div className="card">
        <label className="map-stop-pick">
          ป้าย
          <select value={stops.includes(stop) ? stop : ""} onChange={(e) => onStop(e.target.value)}>
            {!stops.includes(stop) && <option value="">เลือกป้าย (หรือกดจุดบนแผนที่)</option>}
            {stops.map((s) => <option key={s} value={s}>{stopName(s)}</option>)}
          </select>
        </label>
        {next.length === 0 && <p className="muted">หลังเวลานี้ไม่มีรถผ่านป้ายนี้แล้ว</p>}
        {next.map((c) => {
          const m = Math.round(c.time - t);
          return (
            <div key={c.trip.id + "-" + c.pos} className="alt-row map-eta">
              <span><Badge code={c.route.code} color={c.route.color} /> ไป {stopName(c.last)}</span>
              <span><b>{m <= 0 ? "ถึงแล้ว" : `${m} นาที`}</b> <small>{hhmm(c.time)}</small></span>
            </div>
          );
        })}
      </div>
      <div className="card map-legend">
        <span><i style={{ background: "#1f6feb" }} /> วงกลม = รถ · สีบอกตึกที่ไปส่ง ตัวอักษรในวงกลมคือตึกนั้น</span>
        <span><i className="hollow" /> จุดเล็ก = ป้าย (กดเพื่อดูเวลารถคันถัดไป)</span>
        <span><i className="mine" /> ป้ายของฉัน (ตั้งที่หน้าแรก)</span>
      </div>
    </>
  );
}

function ReplaySide({ rep, other, t }: { rep: Replay; other?: Replay; day: Day; t: number; stop: string }) {
  const s = useMemo(() => {
    let waiting = 0, lateNow = 0, maxWait = 0;
    for (const [, at, board, deadline, late] of rep.students) {
      if (at <= t && (board === null || t < board)) { waiting++; maxWait = Math.max(maxWait, t - at); }
      if (late && deadline <= t) lateNow++;
    }
    let onboard = 0, running = 0, full = 0;
    for (const tr of rep.trips) {
      const w = whereReplay(tr, t);
      if (!w) continue;
      running++; onboard += tr.load[w.i];
      if (tr.load[w.i] >= 30) full++;
    }
    return { waiting, lateNow, maxWait, onboard, running, full };
  }, [rep, t]);
  const name = (m: string) => (m === "new" ? "ตารางใหม่" : "ระบบเดิม");
  return (
    <>
      <div className="card">
        <h3>{name(rep.method)} · {hhmm(t)}</h3>
        <div className="stat-row"><span>รถที่วิ่งอยู่</span><b>{s.running} เที่ยว{s.full > 0 && <span className="warn-text"> · เต็ม {s.full}</span>}</b></div>
        <div className="stat-row"><span>คนบนรถ</span><b>{s.onboard} คน</b></div>
        <div className="stat-row"><span>คนรอที่ป้าย</span><b>{s.waiting} คน</b></div>
        <div className="stat-row"><span>รอนานสุดตอนนี้</span><b>{Math.round(s.maxWait)} นาที</b></div>
        <div className="stat-row"><span>สายแล้ว (เลยเวลาต้องถึงตึก)</span><b className={s.lateNow ? "warn-text" : ""}>{s.lateNow} คน</b></div>
      </div>
      <div className="card">
        <h3>ทั้งเช้า</h3>
        <table className="tbl">
          <thead><tr><th></th><th>{name(rep.method)}</th>{other && <th>{name(other.method)}</th>}</tr></thead>
          <tbody>
            {([["ผู้โดยสาร", "riders", ""], ["สาย", "late", " คน"], ["รถที่ต้องใช้", "buses", " คัน"], ["รอเฉลี่ย", "wait_min", " นาที"], ["นั่งรถเฉลี่ย", "ride_min", " นาที"]] as const).map(([label, k, u]) => (
              <tr key={k}><td>{label}</td><td className="num">{fmt(rep[k])}{u}</td>{other && <td className="num">{fmt(other[k])}{u}</td>}</tr>
            ))}
          </tbody>
        </table>
        {rep.no_route > 0 && <p className="muted small">ระบบเดิม: {rep.no_route} คนไม่มีสายรถที่ไปตึกเรียนได้ (นับเป็นสาย)</p>}
      </div>
      <div className="card map-legend">
        <span><i style={{ background: "#3fb68b" }} /> ว่าง (&lt;50%)</span>
        <span><i style={{ background: "#ffb000" }} /> ค่อนข้างแน่น</span>
        <span><i style={{ background: "#e5534b" }} /> เกือบเต็ม / เต็ม (30)</span>
        <span><i className="wait" /> คนรอที่ป้าย</span>
      </div>
      <p className="muted small">ตัวเลขในวงกลม = จำนวนคนบนรถ · ขอบวงกลม = สีของสาย</p>
    </>
  );
}

function fmt(v: number) {
  return Number.isInteger(v) ? String(v) : v.toFixed(1);
}
