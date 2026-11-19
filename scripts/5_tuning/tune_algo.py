"""Tune the parameters of each algorithm (CS303 report 3.3.3), one algorithm at a time.

Design: one-factor-at-a-time around the textbook defaults ("base"): every other config changes
ONE parameter, so each row answers "does this parameter matter?". A full grid of every
combination would need 5-10x more runs than the time left allows.

Same rules as scripts/5_tuning/tune.py: the chosen encoding ("shape", 3 search seeds, K_MAX 10), budget 4,000,
Monday (most riders) and Thursday (most class slots), 2 runs each, measured on the TUNING seeds
201-203 (never the test seeds 101-105). Choice: fewest late students, then fewest buses, then km.

Output: results/tuning_algo/<algo>_runs.csv, <algo>_summary.csv
Run:    python3 scripts/5_tuning/tune_algo.py ga [sa pso aco] [--workers 8]
        python3 scripts/5_tuning/tune_algo.py ga sa pso aco --confirm   (chosen vs base, GA-run seeds 3-5)
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import importlib
import sys
import time

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "tuning_algo"
TUNE_SEEDS = [201, 202, 203]
DAYS = ["จันทร์", "พฤหัสบดี"]
RUNS = [1, 2]

# one-factor-at-a-time: "base" + one change per row
GRIDS = {
    "ga": {"base": {}, "pop20": {"pop": 20}, "pop80": {"pop": 80}, "pc0.7": {"pc": 0.7}, "pc1.0": {"pc": 1.0},
           "mut0.5": {"mut": 0.5}, "mut2": {"mut": 2.0}, "tour2": {"tour": 2}, "tour5": {"tour": 5},
           "elite1": {"elite": 1}, "elite4": {"elite": 4}},
    "sa": {"base": {}, "p0_0.5": {"p0": 0.5}, "p0_0.95": {"p0": 0.95}, "steps20": {"steps": 20},
           "steps100": {"steps": 100}, "end1e-3": {"t_end": 1e-3}, "end1e-7": {"t_end": 1e-7},
           "genes2": {"genes": 2}, "line": {"genes": "line"}},
    "pso": {"base": {}, "swarm20": {"swarm": 20}, "swarm80": {"swarm": 80}, "w0.7": {"w0": 0.7, "w1": 0.7},
            "c2_2": {"c1": 2.0, "c2": 2.0}, "c1_1_c2_2": {"c1": 1.0, "c2": 2.0}, "vmax0.1": {"vmax": 0.1},
            "vmax0.5": {"vmax": 0.5}},
    "aco": {"base": {}, "ants20": {"ants": 20}, "ants80": {"ants": 80}, "rho0.05": {"rho": 0.05},
            "rho0.2": {"rho": 0.2}, "pbest0.01": {"p_best": 0.01}, "pbest0.2": {"p_best": 0.2},
            "gb_every2": {"gb_every": 2}, "gb_every10": {"gb_every": 10},
            "heur_b1": {"heuristic": True, "beta": 1.0}, "heur_b2": {"heuristic": True, "beta": 2.0}},
}


# confirmation: the one-factor winner of each algorithm against "base", on NEW algorithm-run seeds
# (3, 4, 5), so the choice is not just the luck of runs 1-2
CHOSEN = {"ga": {"mut": 0.5}, "sa": {"steps": 20}, "pso": {"swarm": 20}, "aco": {"p_best": 0.2}}
CONFIRM_RUNS = [3, 4, 5]


def job(algo, name, params, day, run_seed):
    import encoding as enc
    import evaluate as ev
    riders, _ = ev.load_demand()
    P = enc.DayProblem(day, riders=riders)
    mod = importlib.import_module(algo)
    t = time.time()
    res = mod.run(P, seed=run_seed, **params)
    secs = time.time() - t
    rs = [P.evaluate(res["best_x"], seed=s) for s in TUNE_SEEDS]
    return {"algo": algo, "name": name, "params": str(params), "day": day, "run": run_seed,
            "evaluations": res["evaluations"], "seconds": round(secs, 1),
            "late_mean": float(np.mean([r["late"] for r in rs])), "late_max": max(r["late"] for r in rs),
            "buses": max(r["buses"] for r in rs), "km": float(np.mean([r["km"] for r in rs])),
            "wait_min": float(np.mean([r["wait_min"] for r in rs])), "best_f_search": res["best_f"]}


def main(algos, workers, confirm=False):
    OUT.mkdir(parents=True, exist_ok=True)
    for algo in algos:
        grid = {"base": {}, "chosen": CHOSEN[algo]} if confirm else GRIDS[algo]
        jobs = [(algo, n, p, d, r) for n, p in grid.items() for d in DAYS for r in (CONFIRM_RUNS if confirm else RUNS)]
        rows, t0 = [], time.time()
        with ProcessPoolExecutor(workers) as pool:
            futs = [pool.submit(job, *j) for j in jobs]
            for k, f in enumerate(as_completed(futs), 1):
                r = f.result(); rows.append(r)
                print(f"[{algo} {k}/{len(jobs)} {time.time() - t0:5.0f}s] {r['name']:12s} {r['day']} run{r['run']}: "
                      f"late {r['late_mean']:.2f} buses {r['buses']} km {r['km']:.0f} evals {r['evaluations']} "
                      f"({r['seconds']}s)", flush=True)
        runs = pd.DataFrame(rows)
        runs.to_csv(OUT / f"{algo}{'_confirm' if confirm else ''}_runs.csv", index=False, encoding="utf-8-sig")
        summ = (runs.groupby(["name", "params"], sort=False)
                    .agg(late_mean=("late_mean", "mean"), late_worst=("late_max", "max"),
                         buses_mean=("buses", "mean"), buses_max=("buses", "max"), km=("km", "mean"),
                         evaluations=("evaluations", "mean"), seconds=("seconds", "mean"))
                    .reset_index().sort_values(["late_mean", "buses_mean", "km"]))
        summ.round(2).to_csv(OUT / f"{algo}{'_confirm' if confirm else ''}_summary.csv", index=False, encoding="utf-8-sig")
        print(summ.round(2).to_string(index=False), flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    workers = 8
    if "--workers" in args:
        i = args.index("--workers"); workers = int(args[i + 1]); del args[i:i + 2]
    confirm = "--confirm" in args
    args = [a for a in args if a != "--confirm"]
    main(args or ["ga"], workers, confirm)
