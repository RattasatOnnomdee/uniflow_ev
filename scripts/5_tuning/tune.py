"""Tune the encoding settings of step 3 (shared by all 4 algorithms), with GA as the test vehicle.

Settings tried:
  search seeds   1, 3, 5        how many sets of students a schedule is scored on while searching
  TOP_K          6, 8, 12       candidate routes per class slot (after the set cover)
  + capacity buffer: 1 search seed, but buses hold only 27 while searching (30 when measured)
Days: Monday (most riders) and Thursday (most class slots); 2 GA runs each.

Measured on TUNING seeds 201-203: a third set of students, separate from the search seeds (0-4)
and from the test seeds (101-105) used for the final results, so tuning cannot leak into them
(like train / validation / test).

Output: results/tuning/tuning_runs.csv (one row per run), tuning_summary.csv, fig_tuning.png
Run: python3 scripts/5_tuning/tune.py            round 1, 40 GA runs (about 2 hours on 10 cores: 10 runs at once slow each other)
     python3 scripts/5_tuning/tune.py --round2   round 2, 8 GA runs added to round 1
     python3 scripts/5_tuning/tune.py --round3   round 3, 16 GA runs of the "shape" encoding added
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import product
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "tuning"
TUNE_SEEDS = [201, 202, 203]
DAYS = ["จันทร์", "พฤหัสบดี"]
GA_RUNS = [1, 2]
CONFIGS = [{"name": f"seeds{s}_k{k}", "search_seeds": s, "top_k": k, "cap_search": 30}
           for s, k in product([1, 3, 5], [6, 8, 12])]
CONFIGS += [{"name": "seeds1_k8_cap27", "search_seeds": 1, "top_k": 8, "cap_search": 27}]
# round 2 (after round 1 showed the capacity buffer and TOP_K 12 both help): combine them, try a bigger buffer
ROUND2 = [{"name": "seeds1_k12_cap27", "search_seeds": 1, "top_k": 12, "cap_search": 27},
          {"name": "seeds1_k8_cap25", "search_seeds": 1, "top_k": 8, "cap_search": 25}]


def job(cfg, day, ga_run):
    import encoding as enc
    import evaluate as ev
    import ga
    import sim
    ev.SEARCH_SEEDS = list(range(cfg["search_seeds"]))
    riders, _ = ev.load_demand()
    P = enc.DayProblem(day, riders=riders, top_k=cfg["top_k"], mode=cfg.get("mode", "pool"),
                       k_max=cfg.get("k_max", enc.K_MAX))
    sim.BUS_CAP = cfg["cap_search"]
    t = time.time()
    res = ga.run(P, seed=ga_run)
    secs = time.time() - t
    sim.BUS_CAP = 30
    rs = [P.evaluate(res["best_x"], seed=s) for s in TUNE_SEEDS]
    return {**cfg, "day": day, "ga_run": ga_run, "genes": P.size, "ga_seconds": round(secs, 1),
            "late_mean": float(np.mean([r["late"] for r in rs])), "late_max": max(r["late"] for r in rs),
            "buses": max(r["buses"] for r in rs), "km": float(np.mean([r["km"] for r in rs])),
            "wait_min": float(np.mean([r["wait_min"] for r in rs])), "riders": rs[0]["riders"]}


# round 3: the "shape" encoding (the algorithm also chooses each line's stops, see encoding.py)
ROUND3 = [{"name": f"shape_seeds{s}_kmax{k}_cap{c}", "mode": "shape", "search_seeds": s, "top_k": k,
           "k_max": k, "cap_search": c}
          for s, k, c in [(1, 10, 27), (1, 10, 30), (3, 10, 30), (1, 6, 27)]]


def main(workers=10, round2=False, round3=False):
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(c, d, g) for c in (ROUND3 if round3 else ROUND2 if round2 else CONFIGS) for d in DAYS for g in GA_RUNS]
    jobs.sort(key=lambda j: -j[0]["search_seeds"])          # long jobs first
    rows, t0 = [], time.time()
    with ProcessPoolExecutor(workers) as pool:
        futs = [pool.submit(job, *j) for j in jobs]
        for k, f in enumerate(as_completed(futs), 1):
            r = f.result(); rows.append(r)
            print(f"[{k}/{len(jobs)} {time.time() - t0:5.0f}s] {r['name']:16s} {r['day']} run{r['ga_run']}: "
                  f"late {r['late_mean']:.2f} buses {r['buses']} km {r['km']:.0f} ({r['ga_seconds']}s)", flush=True)
    runs = pd.DataFrame(rows)
    if round2 or round3:                                     # add to earlier rounds, replacing rows of the same name
        old = pd.read_csv(OUT / "tuning_runs.csv", encoding="utf-8-sig")
        runs = pd.concat([old[~old.name.isin(runs.name)], runs], ignore_index=True)
    runs.to_csv(OUT / "tuning_runs.csv", index=False, encoding="utf-8-sig")

    if "mode" not in runs:
        runs["mode"] = "pool"
    runs["mode"] = runs["mode"].fillna("pool")
    summ = (runs.groupby(["name", "mode", "search_seeds", "top_k", "cap_search"], sort=False)
                .agg(late_mean=("late_mean", "mean"), late_worst=("late_max", "max"), buses_mean=("buses", "mean"),
                     buses_max=("buses", "max"), km=("km", "mean"), ga_seconds=("ga_seconds", "mean"))
                .reset_index().sort_values(["late_mean", "buses_mean", "ga_seconds"]))
    summ.round(2).to_csv(OUT / "tuning_summary.csv", index=False, encoding="utf-8-sig")
    print(summ.round(2).to_string(index=False))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Sukhumvit Set", "Arial Unicode MS", "DejaVu Sans"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for k in [6, 8, 12]:
        g = summ[(summ.top_k == k) & (summ.cap_search == 30) & (summ["mode"] == "pool")].sort_values("search_seeds")
        axes[0].plot(g.search_seeds, g.late_mean, marker="o", label=f"TOP_K = {k}")
        axes[1].plot(g.search_seeds, g.buses_mean, marker="o", label=f"TOP_K = {k}")
    axes[0].set_ylabel("คนสายเฉลี่ยต่อวัน (seed ปรับจูน)"); axes[1].set_ylabel("รถที่ใช้ (คัน)")
    for ax in axes:
        ax.set_xlabel("จำนวน seed ที่ใช้ค้นหา"); ax.set_xticks([1, 3, 5]); ax.legend(frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("ผลการปรับจูนการเข้ารหัส (GA, วันจันทร์และพฤหัสบดี, 2 รอบ)")
    fig.tight_layout(); fig.savefig(OUT / "fig_tuning.png", dpi=160)


if __name__ == "__main__":
    main(round2="--round2" in sys.argv, round3="--round3" in sys.argv)
