"""Run every algorithm several times with the same budget and save the results.

Each run: algorithm + seed, budget = number of solutions evaluated (3 simulation seeds each).
The best solution of each run is evaluated again with 10 simulation seeds for the final numbers.

Output (results/experiment_depot_<version>/, see below):
  runs.csv        one row per run: algo, seed, Z, late rate, B, buses, rounds per bus, seat use, seconds
  histories.csv   best Z after each evaluation, per run (for convergence plots)
  best.json       best solution of each run

Run:  python3 scripts/run_experiment.py [budget] [runs] [lambda1]     default 2000 evaluations, 10 runs, lambda1 0.7
      UNIFLOW_HEADWAY=10 python3 scripts/run_experiment.py 2000 10     fixed-headway version
      output: results/experiment_depot_<free_departures|headway_10>[_lambda_<l1>]/
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = None                       # set in main() from the version that is run
ALGOS = ["RS", "SA", "GA", "PSO", "ACO"]


def one_run(args):
    name, seed, budget = args
    from algorithms import ALGORITHMS
    from model import load_data
    from simulate import SEEDS_FINAL, evaluate
    data = load_data()
    t0 = time.time()
    r = ALGORITHMS[name](data, budget, seed)
    secs = time.time() - t0
    final = evaluate(r["best"], data, seeds=SEEDS_FINAL, detail=True)
    row = dict(algo=name, seed=seed, Z=final["Z"], late_rate=final["late_rate"],
               early_min_per_trip=final["early_min_per_trip"], B=final["B"], km=round(final["D"], 1),
               buses=final["buses"], rounds_per_bus=final["rounds_per_bus"], seat_use=final["seat_use"],
               routes=len(r["best"]), evals=len(r["history"]), Z_search=r["Z"], seconds=round(secs, 1))
    print(f"done {name:4s} seed {seed}: Z {row['Z']:.4f}  late {row['late_rate']:.1%}  B {row['B']}  ({secs:.0f}s)",
          flush=True)
    return row, r["history"], r["best"]


def main():
    global OUT
    budget = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    # output folder name says which version was run, so older results are never overwritten
    points = pd.read_csv(ROOT / "data" / "clean" / "points.csv")
    name = "experiment_depot" if (points["type"] == "depot").any() else "experiment"
    if os.environ.get("UNIFLOW_ROUTING_ONLY"):             # version D: fixed timetable, routes only, km in Z
        name += "_routing_only"
    elif os.environ.get("UNIFLOW_FIXED_FLEET"):              # version C: 5 routes x fixed buses, 1 bus per departure
        name += f"_fleet{os.environ['UNIFLOW_FIXED_FLEET']}_1bus"
    elif os.environ.get("UNIFLOW_HEADWAY"):
        name += f"_headway_{os.environ['UNIFLOW_HEADWAY']}"
    else:
        name += "_free_departures"
    if len(sys.argv) > 3:                                   # trade-off run with another weight
        os.environ["UNIFLOW_LAMBDA1"] = sys.argv[3]          # read by model.py in every worker process
        name += f"_lambda_{sys.argv[3]}"
    OUT = ROOT / "results" / name
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(a, s, budget) for s in range(runs) for a in ALGOS]
    workers = max(1, (os.cpu_count() or 2) - 1)
    print(f"{len(jobs)} runs, budget {budget}, {workers} processes", flush=True)

    rows, hist, best = [], [], {}
    with ProcessPoolExecutor(workers) as ex:
        for row, h, b in ex.map(one_run, jobs):
            rows.append(row)
            hist += [dict(algo=row["algo"], seed=row["seed"], eval=i + 1, best_Z=z) for i, z in enumerate(h)]
            best[f'{row["algo"]}_{row["seed"]}'] = b

    pd.DataFrame(rows).sort_values(["algo", "seed"]).to_csv(OUT / "runs.csv", index=False)
    pd.DataFrame(hist).to_csv(OUT / "histories.csv", index=False)
    (OUT / "best.json").write_text(json.dumps(best, ensure_ascii=False, indent=1))
    print("\n" + pd.DataFrame(rows).groupby("algo")[["Z", "late_rate", "early_min_per_trip", "B", "buses", "rounds_per_bus"]]
          .agg(["mean", "std"]).round(4).to_string())


if __name__ == "__main__":
    main()
