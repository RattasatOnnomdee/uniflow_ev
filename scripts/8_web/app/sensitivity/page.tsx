"use client";
import { StaffNote } from "@/components/ui";
import { useState } from "react";
import sens from "@/public/data/sensitivity.json";

type Row = {
  label: string; scenario: string; late_week: number; late_ci95: number; late_pct: number;
  km_day: number; buses_max: number; buses_day: number; n: number;
};
type Pair = {
  part: string; scenario: string; metric: string; a: string; b: string;
  mean_a: number; mean_b: number; p_holm: number; better: string | null;
};
const S = sens as unknown as { summary?: Row[]; pairwise?: Pair[] };

const SCEN: [string, string][] = [
  ["base", "ปกติ"],
  ["demand-20", "นักศึกษา −20%"],
  ["demand+20", "นักศึกษา +20%"],
  ["speed-20", "รถช้าลง 20%"],
  ["speed+20", "รถเร็วขึ้น 20%"],
  ["speed+20 hold", "รถเร็วขึ้น 20% + กฎห้ามออกก่อนเวลา"],
  ["dwell-20", "จอดสั้นลง 20%"],
  ["dwell-20 hold", "จอดสั้นลง 20% + กฎห้ามออกก่อนเวลา"],
  ["dwell+20", "จอดนานขึ้น 20%"],
  ["worst", "แย่สุดพร้อมกัน (คน +20%, รถช้า 20%, จอดนาน 20%)"],
];
const METHODS = ["GA", "SA", "PSO", "ACO"];
const METRICS = {
  late_week: { th: "คนสาย/สัปดาห์", fmt: (v: number) => v.toFixed(1) },
  buses_day: { th: "รถ/วัน (เฉลี่ย)", fmt: (v: number) => v.toFixed(1) },
  buses_max: { th: "รถในวันที่หนักสุด", fmt: (v: number) => v.toFixed(1) },
  km_day: { th: "กม./วัน", fmt: (v: number) => v.toFixed(0) },
} as const;
type Metric = keyof typeof METRICS;

function find(label: string, scen: string) {
  return S.summary?.find((r) => r.label === label && r.scenario === scen);
}

export default function SensitivityPage() {
  const [part, setPart] = useState<"fixed" | "reopt">("fixed");
  const [metric, setMetric] = useState<Metric>("late_week");
  const cols = part === "fixed" ? ["old-mid (fixed)", ...METHODS.map((m) => `${m} fixed`)] : METHODS.map((m) => `${m} reopt`);
  const scen = SCEN.filter(([s]) => part === "fixed" || !s.endsWith("hold"));
  const vals = scen.flatMap(([s]) => cols.map((c) => find(c, s)?.[metric] ?? NaN)).filter((v) => !isNaN(v) && v > 0);
  const lmax = Math.log10(Math.max(1, ...vals) + 1);
  const shade = (v: number) => {
    if (isNaN(v)) return "transparent";
    const t = metric === "late_week" ? Math.log10(v + 1) / lmax : v / Math.max(...vals);
    return `color-mix(in srgb, var(--warn) ${Math.round(t * 70)}%, transparent)`;
  };
  const pairs = (S.pairwise ?? []).filter((p) => p.part === part && p.better && METHODS.includes(p.a) && METHODS.includes(p.b));

  if (!S.summary) return <p>ยังไม่มีผลการทดสอบความไว: รัน python3 scripts/7_robustness/sensitivity.py --summary แล้ว npm run data</p>;
  return (
    <>
      <StaffNote who="กรรมการและผู้สนใจผลวิจัย" />
      <h1>การทดสอบความไว ±20%</h1>
      <p className="lead">
        ถ้าจำนวนนักศึกษา ความเร็วรถ หรือเวลาจอดต่างจากที่วางแผนไว้ 20% ตารางยังใช้ได้ไหม
      </p>
      <div className="tabs">
        <button className={part === "fixed" ? "on" : ""} onClick={() => setPart("fixed")}>ส่วนที่ 1: ใช้ตารางเดิม</button>
        <button className={part === "reopt" ? "on" : ""} onClick={() => setPart("reopt")}>ส่วนที่ 2: จัดตารางใหม่ตามสภาพ</button>
      </div>
      <p className="muted">
        {part === "fixed"
          ? "ใช้ตารางที่ได้จากการทดลองจริง (วางแผนที่ 40 กม./ชม. จอด 15 วินาที) แต่สภาพจริงเปลี่ยน · 5 รอบ × 5 ชุดนักศึกษา"
          : "ให้ทุก algorithm จัดตารางใหม่โดยรู้สภาพใหม่ · 5 วัน × 3 รอบ × 5 ชุดนักศึกษา (งบ 4,000 ครั้งเท่ากัน)"}
      </p>
      <div className="tabs small-tabs">
        {(Object.keys(METRICS) as Metric[]).map((m) => (
          <button key={m} className={metric === m ? "on" : ""} onClick={() => setMetric(m)}>{METRICS[m].th}</button>
        ))}
      </div>
      <div className="scroll">
        <table className="tbl heat">
          <thead>
            <tr>
              <th>สถานการณ์</th>
              {cols.map((c) => <th key={c} className="num">{c.replace(" fixed", "").replace(" reopt", "").replace("old-mid (fixed)", "ระบบเดิม")}</th>)}
            </tr>
          </thead>
          <tbody>
            {scen.map(([s, th]) => (
              <tr key={s}>
                <td>{th}</td>
                {cols.map((c) => {
                  const r = find(c, s);
                  const v = r?.[metric] ?? NaN;
                  return (
                    <td key={c} className="num" style={{ background: shade(v) }}>
                      {isNaN(v) ? "–" : METRICS[metric].fmt(v)}
                      {r && metric === "late_week" && <small> ±{r.late_ci95.toFixed(1)}</small>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">สีเข้ม = ค่ามาก (แย่) · ± คือช่วงความเชื่อมั่น 95%</p>

      <h2>ผลทดสอบสถิติทีละคู่ (Wilcoxon + Holm, α = 0.05)</h2>
      {pairs.length === 0 ? (
        <p className="muted">ยังไม่มีผลทดสอบสถิติของส่วนนี้</p>
      ) : (
        <div className="scroll">
          <table className="tbl">
            <thead>
              <tr><th>สถานการณ์</th><th>ตัววัด</th><th>คู่</th><th className="num">ค่าเฉลี่ย (คนสาย = ต่อวัน)</th><th className="num">p (Holm)</th><th>ดีกว่า</th></tr>
            </thead>
            <tbody>
              {pairs.map((p, i) => (
                <tr key={i}>
                  <td>{SCEN.find(([s]) => s === p.scenario)?.[1] ?? p.scenario}</td>
                  <td>{p.metric === "late" ? "คนสาย" : p.metric === "buses" ? "รถ" : "กม."}</td>
                  <td>{p.a} vs {p.b}</td>
                  <td className="num">{p.mean_a.toFixed(2)} vs {p.mean_b.toFixed(2)}</td>
                  <td className="num">{p.p_holm < 0.001 ? p.p_holm.toExponential(1) : p.p_holm.toFixed(3)}</td>
                  <td><b>{p.better}</b></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
