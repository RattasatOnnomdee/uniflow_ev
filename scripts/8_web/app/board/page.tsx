"use client";
import { useEffect, useMemo, useState } from "react";
import { DAYS, callsAt, hhmm, servedStops, stopName } from "@/lib/data";
import { Badge, DayTabs, useDay } from "@/components/ui";
import MapSvg from "@/components/MapSvg";
import { dormOf, todayIndex, useProfile } from "@/lib/profile";

/** ViaBus-style board: pick a stop and a time, see the next buses (from the timetable). */
export default function BoardPage() {
  const [di, setDi] = useDay();
  useEffect(() => { const t = todayIndex(); if (t >= 0) setDi(t); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const day = DAYS[di];
  const stops = useMemo(() => servedStops(day).sort((a, b) => stopName(a).localeCompare(stopName(b), "th")), [day]);
  const [stop, setStop] = useState<string>("Dorm");
  const [profile, , loaded] = useProfile();
  const myStop = dormOf(profile)?.home;
  useEffect(() => { if (loaded && myStop) setStop(myStop); }, [loaded, myStop]);
  // live = the real clock (ticks every 30 s) when the chosen day is today; moving the slider stops it
  const [now, setNow] = useState(7 * 60 + 30);
  const [live, setLive] = useState(true);
  const isToday = di === todayIndex();
  useEffect(() => {
    if (!stops.includes(stop)) setStop(stops.includes("Dorm") ? "Dorm" : stops[0]);
  }, [stops, stop]);

  const calls = useMemo(() => callsAt(day, stop), [day, stop]);
  const first = calls[0]?.time ?? 7 * 60, last = calls[calls.length - 1]?.time ?? 12 * 60;
  useEffect(() => {
    if (!live) return;
    const tick = () => {
      const d = new Date();
      // today: the real time; another day: from just before its first bus
      setNow(isToday ? d.getHours() * 60 + d.getMinutes() : Math.floor(first) - 5);
    };
    tick();
    const id = setInterval(tick, 30000);
    return () => clearInterval(id);
  }, [live, isToday, first]);
  const next = calls.filter((c) => c.time >= now - 0.01).slice(0, 6);

  return (
    <>
      <h1>ป้ายรถ</h1>
      <p className="lead">เลือกป้ายและเวลา ดูว่ารถคันไหนจะมาถึงอีกกี่นาที (ตามตาราง)</p>
      <DayTabs day={di} onChange={setDi} />
      <div className="controls card">
        <label>
          ป้าย
          <select value={stop} onChange={(e) => setStop(e.target.value)}>
            {stops.map((s) => <option key={s} value={s}>{stopName(s)}{s === myStop ? " (ป้ายของฉัน)" : ""}</option>)}
          </select>
        </label>
        <label className="grow">
          เวลา <b className="clock">{hhmm(now)}</b>{live && isToday && <span className="tag">ตอนนี้</span>}
          <input type="range" min={7 * 60} max={Math.max(17 * 60, Math.ceil(last))} step={1} value={Math.min(Math.max(now, 7 * 60), Math.max(17 * 60, Math.ceil(last)))}
            onChange={(e) => { setLive(false); setNow(Number(e.target.value)); }} />
        </label>
        {!live && <button className="btn" onClick={() => setLive(true)}>{isToday ? "กลับเป็นเวลาตอนนี้" : "เริ่มจากรถเที่ยวแรก"}</button>}
      </div>

      <div className="split">
        <div>
          <div className="board">
            <div className="board-head">
              <div>
                <div className="board-stop">{stopName(stop)}</div>
                <div className="board-sub">วัน{day.day} · รถเที่ยวแรก {hhmm(first)} · เที่ยวสุดท้าย {hhmm(last)}</div>
              </div>
              <div className="board-clock">{hhmm(now)}</div>
            </div>
            {next.length === 0 && (
              <div className="board-empty">
                ไม่มีรถผ่านป้ายนี้แล้ว{isToday && live ? "วันนี้" : "หลังเวลานี้"}
                <small>รถรับส่งวิ่งเฉพาะช่วงก่อนคาบแรกของวัน · เที่ยวแรกของวัน{day.day} {hhmm(first)}</small>
              </div>
            )}
            {next.map((c) => {
              const mins = Math.round(c.time - now);
              return (
                <div key={c.trip.id + "-" + c.pos} className="board-row">
                  <Badge code={c.route.code} color={c.route.color} big />
                  <div className="board-dest">
                    ไป {stopName(c.last)}
                    <small>{c.route.old ? c.route.label : c.route.label.split(" · ").slice(1).join(" · ")}</small>
                  </div>
                  <div className="board-eta">
                    {mins <= 0 ? <b>ถึงแล้ว</b> : <><b>{mins}</b> นาที</>}
                    <small>{hhmm(c.time)}</small>
                  </div>
                </div>
              );
            })}
            <div className="board-foot">รถจะไม่ออกจากป้ายก่อนเวลาในตาราง</div>
          </div>
        </div>
        <div className="side">
          <div className="card"><MapSvg routes={[...new Map(calls.map((c) => [c.route.id, c.route])).values()]} focusStop={stop} /></div>
          <div className="card">
            <h3>เวลารถผ่านป้ายนี้ทั้งวัน</h3>
            <div className="chips">
              {calls.map((c) => (
                <span key={c.trip.id + "-" + c.pos} className={"chip" + (c.time < now - 0.01 ? " past" : "")}>
                  <Badge code={c.route.code} color={c.route.color} /> {hhmm(c.time)}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
