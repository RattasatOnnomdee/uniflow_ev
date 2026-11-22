"""The experiment: GA, SA, PSO and ACO each design the bus routes, for each fixed headway.
Random Search (RS, same budget) is the baseline the algorithms must beat.

For every headway (minutes between departures, the same for every line) and every algorithm,
SEEDS independent runs with the same evaluation budget (search_common.BUDGET). The old routes
(problem.old_lines) are run with the same timetable as the baseline.

Output: results/experiment/runs.csv       one row per run: score F, late, buses, trips, occupancy, routes
        results/experiment/baseline.csv   the old routes at each headway
        results/experiment/histories.csv  best score so far after each evaluation (convergence)

Run: python3 scripts/4_experiment/run_experiment.py [--headways 10,5,3] [--seeds 10] [--workers 10] [--resume]
Then: python3 scripts/4_experiment/report.py
"""
import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]

import aco  # noqa: E402
import ga  # noqa: E402
import problem  # noqa: E402
import pso  # noqa: E402
import rs  # noqa: E402
import sa  # noqa: E402
import sim  # noqa: E402
from search_common import BUDGET  # noqa: E402

ALGOS = {"GA": ga.run, "SA": sa.run, "PSO": pso.run, "ACO": aco.run, "RS": rs.run}
OUT = sim.ROOT / "results" / "experiment"
_problems = {}


def get_problem(headway):
    if headway not in _problems:
        _problems[headway] = problem.RouteProblem(sim.World(headway))
    return _problems[headway]


def one_run(job):
    headway, algo, seed, budget = job
    P = get_problem(headway)
    res = ALGOS[algo](P, seed=seed, budget=budget)
    r = P.evaluate(res["best_x"])
    row = {"headway": headway, "algorithm": algo, "seed": seed, "F": round(r["F"], 4), "late": r["late"],
           "late_pct": round(100 * r["late"] / P.world.riders, 2), "buses": r["buses"], "trips": r["trips"],
           "used_trips": r["used_trips"], "occupancy_pct": round(100 * r["occupancy"], 1),
           "lines": len(P.decode(res["best_x"])), "routes": " | ".join(P.describe(res["best_x"])),
           "best_x": " ".join(map(str, res["best_x"])), "evaluations": res["evaluations"], "seconds": res["seconds"]}
    hist = pd.DataFrame(res["history"], columns=["evaluation", "best_F"]).assign(headway=headway, algorithm=algo, seed=seed)
    print(f"H={headway:>2} {algo:<3} seed {seed}: F {row['F']:.3f}  late {row['late']}  buses {row['buses']}  "
          f"({row['seconds']} s)", flush=True)
    return row, hist


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headways", default="10,5,3")
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--budget", type=int, default=BUDGET)
    ap.add_argument("--algos", default=",".join(ALGOS))
    ap.add_argument("--resume", action="store_true", help="keep runs already in runs.csv")
    a = ap.parse_args()
    headways = [int(h) for h in a.headways.split(",")]
    OUT.mkdir(parents=True, exist_ok=True)

    base = []
    for h in headways:
        P = get_problem(h)
        if h == headways[0]:
            for name, line in problem.old_lines(P.world).items():
                print(f"old route {name}: {' -> '.join(P.world.points[p] for p in line)}")
        lines = list(problem.old_lines(P.world).values())
        r = sim.simulate(P.world, lines)
        base.append({"headway": h, "algorithm": "old routes", "F": round(P.score(r), 4), "late": r["late"],
                     "late_pct": round(100 * r["late"] / P.world.riders, 2), "buses": r["buses"], "trips": r["trips"],
                     "used_trips": r["used_trips"], "occupancy_pct": round(100 * r["occupancy"], 1), "lines": len(lines),
                     "routes": " | ".join(" -> ".join(P.world.points[p] for p in l) for l in lines)})
    pd.DataFrame(base).to_csv(OUT / "baseline.csv", index=False, encoding="utf-8-sig")

    # every finished run is appended at once, so a stopped experiment resumes where it was
    runs_f, hist_f = OUT / "runs.csv", OUT / "histories.csv"
    done = set()
    if a.resume and runs_f.exists():
        old = pd.read_csv(runs_f, encoding="utf-8-sig")
        done = set(zip(old["headway"], old["algorithm"], old["seed"]))
    else:
        runs_f.unlink(missing_ok=True); hist_f.unlink(missing_ok=True)
    jobs = [(h, algo, s, a.budget) for h in headways for algo in a.algos.split(",") for s in range(a.seeds)
            if (h, algo, s) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already done)", flush=True)
    with Pool(a.workers) as pool:
        for row, hist in pool.imap_unordered(one_run, jobs):
            pd.DataFrame([row]).to_csv(runs_f, mode="a", header=not runs_f.exists(), index=False, encoding="utf-8-sig")
            hist.to_csv(hist_f, mode="a", header=not hist_f.exists(), index=False)
    print(f"saved {len(jobs)} runs to {OUT}", flush=True)

if __name__ == "__main__":
    main()
