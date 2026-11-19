"""The final experiment: GA, SA, PSO, ACO (+ ACO with heuristic, extra) against the old timetable.

Design (docs, sections 8-9):
  every algorithm x every weekday x REPS independent runs (algorithm seeds 1001-1005, never used before)
  each run: the shape encoding, 3 search seeds, 4,000 evaluations, the tuned parameters (module defaults)
  each run's best schedule is then measured on the 5 TEST seeds 101-105 (students never seen in search)
  -> per algorithm and day: 5 runs x 5 test seeds = 25 measurements
The old timetable (old-mid, and old + 30 buses) comes from results/baseline (same students, same test
seeds); its value for a test seed is paired with every run of that seed ("seed" = "<run>-<test seed>").

Output (results/experiment/): runs.csv, passengers.csv, report tables and figures (scripts/6_experiment/report.py),
schedules/<algo>_<day>_run<k>.npy (best genes), histories.csv (convergence), timetable_<algo>.csv
Run: python3 scripts/6_experiment/run_experiment.py [--workers 10]   (about 3 hours on 10 cores)
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other
import evaluate as ev  # noqa: E402
import report  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "experiment"
REPS = [1, 2, 3, 4, 5]
RUN_SEED = 1000                       # algorithm seed = RUN_SEED + run
ALGOS = {"GA": ("ga", {}), "SA": ("sa", {}), "PSO": ("pso", {}), "ACO": ("aco", {}),
         "ACO+h": ("aco", {"heuristic": True, "beta": 1.0})}
SLOW_FIRST = ["ACO+h", "PSO", "SA", "GA", "ACO"]
BASELINES = ["old-mid", "old-30bus"]


def job(algo, day, rep):
    import importlib
    import encoding as enc
    import sim
    mod_name, params = ALGOS[algo]
    riders, _ = ev.load_demand()
    P = enc.DayProblem(day, riders=riders)
    t = time.time()
    res = importlib.import_module(mod_name).run(P, seed=RUN_SEED + rep, **params)
    secs = time.time() - t
    trips = P.decode(res["best_x"])
    plan = sim.plan_index(P.net, trips)
    runs, pax_rows = [], []
    for s in ev.TEST_SEEDS:
        r = ev.evaluate_day(P.net, trips, P.riders, s, P.day_index, plan, keep_passengers=True)
        key = f"{rep}-{s}"
        runs.append({"method": algo, "day": day, "seed": key, "run": rep, "test_seed": s,
                     "riders": r["riders"], "late": r["late"], "buses": r["buses"],
                     "buses_per_route": r["buses_per_route"], "vehicle_km": r["km"],
                     "deadhead_km": r["deadhead_km"], "trips": r["trips"], "wait_min": r["wait_min"],
                     "ride_min": r["ride_min"], "too_early": r["too_early"], "fitness": r["fitness"],
                     "search_seconds": round(secs, 1)})
        for p in r["_pax"]:
            pax_rows.append({"method": algo, "seed": key, "day": day, "student_id": p["student_id"],
                             "program": p["program"], "year": p["year"], "home_stop": p["home_stop"],
                             "board_stop": p["board_stop"], "building": p["building"], "start": p["start"],
                             "deadline": p["deadline"], "planned_bus": p["planned_bus"], "at_stop": p["at_stop"],
                             "board_t": p["board_t"], "route": p["route"], "alight_stop": p["alight_stop"],
                             "in_class": p["in_class"], "late": p["status"] != "on_time",
                             "late_cause": p["late_cause"]})
    hist = pd.DataFrame(res["history"], columns=["evaluations", "best_f"]).assign(algo=algo, day=day, run=rep)
    desc = pd.DataFrame(P.describe(res["best_x"])).assign(algo=algo, day=day, run=rep)
    return algo, day, rep, res["best_x"], runs, pax_rows, hist, desc, secs


def baseline_rows(n_walk):
    """old-mid / old-30bus from results/baseline, repeated for every run key of their test seed."""
    b = ROOT / "results" / "baseline"
    runs = pd.read_csv(b / "runs.csv", encoding="utf-8-sig")
    pax = pd.read_csv(b / "passengers.csv", encoding="utf-8-sig")
    runs, pax = runs[runs.method.isin(BASELINES)], pax[pax.method.isin(BASELINES)]
    out_r, out_p = [], []
    for rep in REPS:
        out_r.append(runs.assign(run=rep, test_seed=runs.seed, seed=[f"{rep}-{s}" for s in runs.seed]))
        out_p.append(pax.assign(seed=[f"{rep}-{s}" for s in pax.seed]))
    return pd.concat(out_r, ignore_index=True), pd.concat(out_p, ignore_index=True)


def main(workers=10):
    (OUT / "schedules").mkdir(parents=True, exist_ok=True)
    riders, walkers = ev.load_demand()
    jobs = [(a, d, r) for a in SLOW_FIRST for d in reversed(ev.DAYS) for r in REPS]
    runs, pax, hists, descs, t0 = [], [], [], [], time.time()
    with ProcessPoolExecutor(workers) as pool:
        futs = [pool.submit(job, *j) for j in jobs]
        for k, f in enumerate(as_completed(futs), 1):
            algo, day, rep, x, r, p, h, d, secs = f.result()
            np.save(OUT / "schedules" / f"{algo}_{day}_run{rep}.npy", x)
            n_walk = int((walkers["day"] == day).sum())
            for row in r:
                row["student_days"] = row["riders"] + n_walk
            runs += r; pax += p; hists.append(h); descs.append(d)
            late = np.mean([row["late"] for row in r])
            print(f"[{k}/{len(jobs)} {time.time() - t0:6.0f}s] {algo:6s} {day} run{rep}: late {late:.1f} "
                  f"buses {r[0]['buses']} ({secs:.0f}s)", flush=True)
    order = {m: i for i, m in enumerate(BASELINES + list(ALGOS))}
    br, bp = baseline_rows(None)
    runs = pd.concat([br, pd.DataFrame(runs)], ignore_index=True)
    runs = runs.sort_values(["method", "day", "seed"], key=lambda c: c.map(order) if c.name == "method" else c)
    runs.to_csv(OUT / "runs.csv", index=False, encoding="utf-8-sig")
    pd.concat([bp, pd.DataFrame(pax)], ignore_index=True).to_csv(OUT / "passengers.csv", index=False,
                                                                  encoding="utf-8-sig")
    pd.concat(hists, ignore_index=True).to_csv(OUT / "histories.csv", index=False, encoding="utf-8-sig")
    pd.concat(descs, ignore_index=True).to_csv(OUT / "schedules.csv", index=False, encoding="utf-8-sig")
    report.report(OUT, ref="old-mid")
    print(pd.read_csv(OUT / "table1_summary.csv", encoding="utf-8-sig", index_col=0).to_string())


if __name__ == "__main__":
    args = sys.argv[1:]
    main(int(args[args.index("--workers") + 1]) if "--workers" in args else 10)
