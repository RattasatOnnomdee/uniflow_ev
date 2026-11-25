"""Run every algorithm several times with the same budget and save the results.

Each run: algorithm + seed, budget = number of solutions evaluated (3 simulation seeds each).
The best solution of each run is evaluated again with 10 simulation seeds for the final numbers.

Output (results/experiment_depot_routing_only/, or results/weight_sweep/lambda_<l1>/ when lambda1 is given):
  runs.csv        one row per run: algo, seed, lambda1, Z, late rate, extra wait, B, km per day, buses,
                  rounds per bus, seat use, wait before class (mean, max), skipped departures, feasible, seconds
  histories.csv   best Z after each evaluation, per run (for convergence plots)
  archive.csv     every solution evaluated while searching (3 seeds): Z, late rate, E per trip, km, B
                  (for the Pareto front of late rate vs distance)
  best.json       best solution of each run

Run:  python3 scripts/run_experiment.py [budget] [runs] [lambda1]
      default 2000 evaluations, 10 runs, lambda1 = model.LAMBDA[0] (0.5); lambda2 = 1 - lambda1
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAIN_OUT = ROOT / "results" / "experiment_depot_routing_only"
SWEEP_OUT = ROOT / "results" / "weight_sweep"
ALGOS = ["SA", "GA", "PSO", "ACO"]


def one_run(args):
    name, seed, budget, l1 = args
    import simulate
    from algorithms import ALGORITHMS
    from model import load_data
    from simulate import SEEDS_FINAL, evaluate
    simulate.LAMBDA = (l1, round(1 - l1, 10))      # the same weights for every algorithm in this experiment
    data = load_data()
    t0 = time.time()
    r = ALGORITHMS[name](data, budget, seed)
    secs = time.time() - t0
    final = evaluate(r["best"], data, seeds=SEEDS_FINAL, detail=True)
    row = dict(algo=name, seed=seed, lambda1=l1, Z=final["Z"], L=final["L"], late_rate=final["late_rate"],
               f_D=final["f_D"], early_rate=final["early_rate"], early_min_per_trip=final["early_min_per_trip"], B=final["B"], km=round(final["D"], 1),
               buses=final["buses"], rounds_per_bus=final["rounds_per_bus"], seat_use=final["seat_use"],
               wait_mean_min=final["wait_mean_min"], wait_max_min=final["wait_max_min"],
               skipped_departures=final["skipped_departures"], feasible=final["feasible"],
               routes=len(r["best"]), evals=len(r["history"]), Z_search=r["Z"], seconds=round(secs, 1))
    print(f"done {name:4s} seed {seed}: Z {row['Z']:.4f}  late {row['late_rate']:.1%}  B {row['B']}  ({secs:.0f}s)",
          flush=True)
    return row, r["history"], r["best"], r["archive"]


def main():
    budget = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    from model import LAMBDA
    l1 = round(float(sys.argv[3]), 4) if len(sys.argv) > 3 else LAMBDA[0]
    OUT = SWEEP_OUT / f"lambda_{l1:.1f}" if len(sys.argv) > 3 else MAIN_OUT
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(a, s, budget, l1) for s in range(runs) for a in ALGOS]
    workers = max(1, (os.cpu_count() or 2) - 1)
    print(f"{len(jobs)} runs, budget {budget}, lambda = ({l1}, {round(1 - l1, 4)}), {workers} processes -> {OUT}",
          flush=True)

    rows, hist, best, arch = [], [], {}, []
    with ProcessPoolExecutor(workers) as ex:
        for row, h, b, a in ex.map(one_run, jobs):
            rows.append(row)
            hist += [dict(algo=row["algo"], seed=row["seed"], eval=i + 1, best_Z=z) for i, z in enumerate(h)]
            arch += [dict(algo=row["algo"], seed=row["seed"], **x) for x in a]
            best[f'{row["algo"]}_{row["seed"]}'] = b

    pd.DataFrame(rows).sort_values(["algo", "seed"]).to_csv(OUT / "runs.csv", index=False)
    pd.DataFrame(hist).to_csv(OUT / "histories.csv", index=False)
    pd.DataFrame(arch).to_csv(OUT / "archive.csv", index=False)
    (OUT / "best.json").write_text(json.dumps(best, ensure_ascii=False, indent=1))
    print("\n" + pd.DataFrame(rows).groupby("algo")[["Z", "late_rate", "early_min_per_trip", "B", "buses", "rounds_per_bus"]]
          .agg(["mean", "std"]).round(4).to_string())


if __name__ == "__main__":
    main()
