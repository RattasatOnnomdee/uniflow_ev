"""Final evaluation: every run's best routes (and the old routes) simulated REPS more times.

During the search the random draws are fixed (sim.SIM_SEED, the dorms of demand.csv). Here every
replication i uses another simulation seed AND deals the students to the dorm buildings again
(sim.World(dorm_seed=i); the real data only gives the number of students per dorm), so the reported
late % is a mean over many possible mornings, not one lucky draw.

Output: results/experiment/replications.csv   one row per (headway, method, seed, replication)

Run: python3 scripts/4_experiment/replicate.py [--reps 30] [--workers 10]   (after run_experiment.py)
"""
import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]

import problem  # noqa: E402
import sim  # noqa: E402

OUT = sim.ROOT / "results" / "experiment"
REP_SEED = 10_000
_worlds = {}


def world(h, rep):
    if (h, rep) not in _worlds:
        _worlds[(h, rep)] = sim.World(h, dorm_seed=REP_SEED + rep)
    return _worlds[(h, rep)]


def replicate(job):
    h, algo, seed, lines, reps = job
    rows = []
    for i in range(reps):
        w = world(h, i)
        r = sim.simulate(w, lines, seed=REP_SEED + i)
        rows.append({"headway": h, "algorithm": algo, "seed": seed, "rep": i, "late": r["late"],
                     "riders": r["riders"], "late_pct": round(100 * r["late"] / r["riders"], 3),
                     "buses": r["buses"], "occupancy_pct": round(100 * r["occupancy"], 2)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=30)
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()
    runs = pd.read_csv(OUT / "runs.csv", encoding="utf-8-sig")
    jobs = []
    for h in sorted(runs["headway"].unique()):
        P = problem.RouteProblem(sim.World(h))
        jobs.append((h, "old routes", 0, list(problem.old_lines(P.world).values()), a.reps))
        for r in runs[runs["headway"] == h].itertuples():
            jobs.append((h, r.algorithm, r.seed, P.decode(np.array(list(map(int, r.best_x.split())))), a.reps))
    with Pool(a.workers) as pool:
        out = pool.map(replicate, jobs, chunksize=2)
    df = pd.DataFrame([row for rows in out for row in rows])
    df.to_csv(OUT / "replications.csv", index=False, encoding="utf-8-sig")
    print(df.groupby(["headway", "algorithm"])["late_pct"].agg(["mean", "std"]).round(2).to_string())


if __name__ == "__main__":
    main()
