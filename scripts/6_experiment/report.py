"""Shared tables and charts for every method (baseline, GA, SA, PSO, ACO).

Every experiment saves two files in results/<experiment>/:
  runs.csv       -> one row per method x day x seed: riders, late, buses, vehicle_km
  passengers.csv -> one row per method x seed x student-day: start, board_stop, late, late_cause
report(folder) turns them into:
  table1_summary.csv   per method, per week, mean +- 95% CI over seeds (the headline table)
  table2_by_day.csv    day x method, late students per day, mean +- 95% CI
  table3_causes.csv    method x late cause, late student-days per week
  vs_<ref>_by_day.csv  paired difference to the reference method per day (+ days improved, Wilcoxon p)
  fig_late_by_day.png  grouped bars (day x method) with 95% CI error bars
  fig_heatmap_<m>.png  day x class start time, % late, one per method
  fig_causes.png       late student-days per week split by cause

How to read an improvement: compare methods on the SAME day (same students, same random numbers),
never one day with another day. A method is better if it is lower on every day and the paired
95% CI of the difference does not include 0.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
CAUSE_TH = {"no_route": "ไม่มีสายไปตึกเรียน", "no_bus_in_time": "ไม่มีเที่ยวที่ทันตามตาราง",
            "bus_full": "รถเที่ยวที่ตั้งใจเต็ม", "bus_slow": "รถช้ากว่าตาราง"}
plt.rcParams["font.family"] = ["Sukhumvit Set", "Arial Unicode MS", "DejaVu Sans"]   # Thonburi shows dotted circles in matplotlib


def ci(x):
    """mean and half-width of the 95% t confidence interval."""
    x = np.asarray(x, dtype=float)
    if len(x) < 2:
        return x.mean(), 0.0
    return x.mean(), stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


def fmt(x, nd=1):
    m, h = ci(x)
    return f"{m:.{nd}f} ± {h:.{nd}f}"


def weekly(runs, pax):
    """Per method x seed: the week's numbers."""
    w = runs.groupby(["method", "seed"]).agg(late=("late", "sum"), riders=("riders", "sum"),
                                              student_days=("student_days", "sum"),
                                              buses=("buses", "max"), vehicle_km=("vehicle_km", "mean"),
                                              **({"buses_per_route": ("buses_per_route", "max")}
                                                 if "buses_per_route" in runs else {}))
    once = (pax[pax["late"]].groupby(["method", "seed"])["student_id"].nunique()
            .reindex(w.index, fill_value=0))
    w["students_late_once"] = once
    w["late_pct"] = 100 * w["late"] / w["student_days"]
    return w.reset_index()


def report(folder, ref=None):
    folder = Path(folder)
    runs = pd.read_csv(folder / "runs.csv", encoding="utf-8-sig")
    pax = pd.read_csv(folder / "passengers.csv", encoding="utf-8-sig")
    methods = list(dict.fromkeys(runs["method"]))
    ref = ref or methods[0]

    # table 1: headline, per week
    w = weekly(runs, pax)
    students = pax.groupby("method")["student_id"].nunique().iloc[0]
    t1 = pd.DataFrame({m: {
        "คนสาย/สัปดาห์ (คน×วัน)": fmt(g["late"]),
        "% สาย": fmt(g["late_pct"]),
        f"นักศึกษาที่สาย ≥1 ครั้ง/สัปดาห์ (จาก {students} คน)": fmt(g["students_late_once"]),
        "รถที่ต้องใช้ (วันที่หนักสุด, ใช้รถร่วมกันทุกสาย)": fmt(g["buses"]),
        **({"รถที่ต้องใช้ ถ้าแต่ละสายมีรถของตัวเอง": fmt(g["buses_per_route"])} if "buses_per_route" in g else {}),
        "ระยะวิ่งรวม (กม./วัน)": fmt(g["vehicle_km"], 0),
    } for m, g in w.groupby("method", sort=False)})[methods]
    t1.to_csv(folder / "table1_summary.csv", encoding="utf-8-sig")

    # table 2: late per day
    t2 = runs.pivot_table(index="day", columns="method", values="late", aggfunc=fmt, sort=False)
    t2 = t2.reindex(index=DAYS, columns=methods)
    riders = runs.groupby("day")["riders"].first().reindex(DAYS)
    t2.insert(0, "คนนั่งรถ", riders)
    t2.to_csv(folder / "table2_by_day.csv", encoding="utf-8-sig")

    # table 3: why late
    late = pax[pax["late"]]
    t3 = (late.groupby(["method", "late_cause"]).size() / pax["seed"].nunique()).unstack(fill_value=0)
    t3 = t3.reindex(index=methods, columns=list(CAUSE_TH), fill_value=0).rename(columns=CAUSE_TH).round(1)
    t3.to_csv(folder / "table3_causes.csv", encoding="utf-8-sig")

    # paired comparison with the reference method, per day (same day, same seed)
    rows = []
    a = runs.set_index(["method", "day", "seed"])["late"]
    for m in methods:
        if m == ref:
            continue
        diffs_all = []
        for day in DAYS:
            d = (a[ref].loc[day] - a[m].loc[day]).values          # > 0: m has fewer late students
            diffs_all += list(d)
            mean, half = ci(d)
            rows.append({"method": m, "day": day, "late_ref": a[ref].loc[day].mean(),
                         "late_method": a[m].loc[day].mean(), "fewer_late": round(mean, 1),
                         "ci95": round(half, 1), "sure": mean - half > 0})
        p = stats.wilcoxon(diffs_all).pvalue if np.any(np.asarray(diffs_all) != 0) else 1.0
        rows.append({"method": m, "day": "ทั้งสัปดาห์", "fewer_late": round(np.mean(diffs_all) * 5, 1),
                     "days_better": sum(r["sure"] for r in rows if r["method"] == m and r["day"] in DAYS),
                     "wilcoxon_p": p})
    if rows:
        pd.DataFrame(rows).to_csv(folder / f"vs_{ref}_by_day.csv", index=False, encoding="utf-8-sig")

    # Friedman test: do the methods differ at all? blocks = (day, seed), compared on late students
    if len(methods) >= 3:
        wide = runs.pivot_table(index=["day", "seed"], columns="method", values="late")[methods]
        stat, p = stats.friedmanchisquare(*[wide[m].values for m in methods])
        ranks = wide.rank(axis=1).mean().round(2)
        pd.DataFrame({"mean_rank (1 = fewest late)": ranks}).assign(
            friedman_chi2=round(stat, 2), friedman_p=p).to_csv(folder / "friedman.csv", encoding="utf-8-sig")

    # figure: late per day, grouped bars + CI
    fig, ax = plt.subplots(figsize=(10, 4.8))
    width = 0.8 / len(methods)
    for k, m in enumerate(methods):
        st = [ci(runs[(runs.method == m) & (runs.day == d)]["late"]) for d in DAYS]
        ax.bar(np.arange(len(DAYS)) + (k - (len(methods) - 1) / 2) * width, [s[0] for s in st], width,
               yerr=[s[1] for s in st], capsize=3, label=m)
    ax.set_xticks(range(len(DAYS)), DAYS)
    ax.set_ylabel("นักศึกษาที่สาย (คน)")
    ax.set_title("นักศึกษาที่ไปคาบแรกไม่ทัน แยกรายวัน (ค่าเฉลี่ย ± 95% CI)")
    ax.legend(frameon=False, ncol=min(len(methods), 6))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(folder / "fig_late_by_day.png", dpi=160); plt.close(fig)

    # figure: heatmap day x start time per method
    starts = sorted(pax["start"].unique())
    for m in methods:
        g = pax[pax.method == m].groupby(["day", "start"])["late"].mean().unstack() * 100
        g = g.reindex(index=DAYS, columns=starts)
        n = pax[pax.method == m].groupby(["day", "start"]).size().unstack().reindex(index=DAYS, columns=starts)
        n = n / pax["seed"].nunique()
        fig, ax = plt.subplots(figsize=(1.1 * len(starts) + 2, 3.6))
        im = ax.imshow(g.values, cmap="Reds", vmin=0, vmax=100, aspect="auto")
        for i in range(len(DAYS)):
            for j in range(len(starts)):
                if not np.isnan(g.values[i, j]):
                    ax.text(j, i, f"{g.values[i, j]:.0f}%\n({n.values[i, j]:.0f})", ha="center",
                            va="center", fontsize=8, color="white" if g.values[i, j] > 60 else "black")
        ax.set_xticks(range(len(starts)), [f"{int(s) // 60:02d}:{int(s) % 60:02d}" for s in starts])
        ax.set_yticks(range(len(DAYS)), DAYS)
        ax.set_title(f"{m}: % สาย ตามวันและเวลาเริ่มคาบ (วงเล็บ = คนนั่งรถ)")
        fig.colorbar(im, ax=ax, label="% สาย")
        fig.tight_layout(); fig.savefig(folder / f"fig_heatmap_{m}.png", dpi=160); plt.close(fig)

    # figure: causes
    fig, ax = plt.subplots(figsize=(9, 0.6 * len(methods) + 1.6))
    left = np.zeros(len(methods))
    for c in t3.columns:
        ax.barh(methods, t3[c].values, left=left, label=c); left += t3[c].values
    ax.invert_yaxis(); ax.set_xlabel("คนสาย/สัปดาห์ (คน×วัน)")
    ax.set_title("สาเหตุที่สาย"); ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(folder / "fig_causes.png", dpi=160); plt.close(fig)

    return t1, t2, t3
