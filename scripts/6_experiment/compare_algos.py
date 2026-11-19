"""Pairwise comparison between algorithms (results/experiment) and the daily route / bus table of
one algorithm. Run after scripts/6_experiment/run_experiment.py.

  pairwise_late.csv   Wilcoxon signed-rank on late students, paired by (day, run, test seed): the
                      same students and the same random arrivals, only the schedule differs.
                      Holm correction over all pairs (several tests at once).
  pairwise_buses.csv  the same on buses per (day, run).
  fig_convergence.png best-so-far late / buses vs evaluations (mean of 25 runs).
  routes_<algo>.csv   per day and run: lines (routes), trips, buses (shared), buses if every route
                      had its own, km.
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

OUT = Path(__file__).resolve().parents[2] / "results" / "experiment"
ALGOS = ["GA", "SA", "PSO", "ACO", "ACO+h"]
DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for i, k in enumerate(order):
        run = max(run, min(1.0, (len(p) - i) * p[k]))
        adj[k] = run
    return adj


def pairwise(runs, col, keys):
    rows = []
    for a, b in itertools.combinations(ALGOS, 2):
        x = runs[runs.method == a].set_index(keys)[col]
        y = runs[runs.method == b].set_index(keys)[col]
        x, y = x.align(y, join="inner")
        d = x - y
        p = wilcoxon(x, y).pvalue if (d != 0).any() else 1.0
        rows.append({"a": a, "b": b, "pairs": len(d), f"{col}_a": x.mean(), f"{col}_b": y.mean(),
                     "a_minus_b": d.mean(), "a_better": int((d < 0).sum()), "b_better": int((d > 0).sum()),
                     "ties": int((d == 0).sum()), "wilcoxon_p": p})
    t = pd.DataFrame(rows)
    t["p_holm"] = holm(t.wilcoxon_p)
    t["sure (p_holm<0.05)"] = t.p_holm < 0.05
    return t


def route_table(algo, sched, runs):
    r = runs[runs.method == algo].groupby(["day", "run"]).agg(
        buses=("buses", "first"), own_buses=("buses_per_route", "first"), km=("vehicle_km", "first"),
        late=("late", "mean")).reset_index()
    s = sched[sched.algo == algo]
    g = s.groupby(["day", "run"]).agg(lines=("route", "size"), routes=("route", "nunique"),
                                      trips=("trips", "sum"),
                                      old_routes=("route", lambda v: v[v.str.startswith("OLD")].nunique()),
                                      stops_per_route=("stops", lambda v: np.mean([len(x.split(" → ")) for x in v]))
                                      ).reset_index()
    t = g.merge(r, on=["day", "run"])
    t["day"] = pd.Categorical(t.day, DAYS, ordered=True)
    return t.sort_values(["day", "run"])


def convergence(out=OUT):
    """fig_convergence.png: best-so-far late students (search seeds, summed) and buses vs evaluations,
    mean over the 25 runs (5 days x 5 runs) of each algorithm. Read from the fitness:
    late = F // 1e9, buses = (F mod 1e9) // 1e6 (section 6.4)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    h = pd.read_csv(out / "histories.csv")
    h["late"] = h.best_f // 1e9
    h["buses"] = (h.best_f % 1e9) // 1e6
    m = h.groupby(["algo", "evaluations"])[["late", "buses"]].mean().reset_index()
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    for a in ALGOS:
        d = m[m.algo == a]
        ax[0].plot(d.evaluations, d.late, label=a)
        ax[1].plot(d.evaluations, d.buses, label=a)
    ax[0].set_yscale("symlog", linthresh=1)
    ax[0].set_title("late students (search seeds 0-2, best so far)")
    ax[1].set_title("buses (best so far)")
    for x in ax:
        x.set_xlabel("evaluations")
        x.grid(alpha=0.3)
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(out / "fig_convergence.png", dpi=150)
    at = m[m.evaluations.isin([40, 400, 1000, 2000, 4000])].pivot(index="evaluations", columns="algo")
    print(at.round(1))


if __name__ == "__main__":
    algo = sys.argv[1] if len(sys.argv) > 1 else "GA"
    runs = pd.read_csv(OUT / "runs.csv")
    runs = runs[runs.method.isin(ALGOS)]
    pl = pairwise(runs, "late", ["day", "run", "test_seed"])
    one = runs.drop_duplicates(["method", "day", "run"])
    pb = pairwise(one, "buses", ["day", "run"])
    pk = pairwise(one, "vehicle_km", ["day", "run"])
    pl.to_csv(OUT / "pairwise_late.csv", index=False, encoding="utf-8-sig")
    pb.to_csv(OUT / "pairwise_buses.csv", index=False, encoding="utf-8-sig")
    pk.to_csv(OUT / "pairwise_km.csv", index=False, encoding="utf-8-sig")
    rt = route_table(algo, pd.read_csv(OUT / "schedules.csv"), runs)
    rt.to_csv(OUT / f"routes_{algo}.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 200)
    for name, t in [("late", pl), ("buses", pb), ("km", pk)]:
        print("==", name)
        print(t.round(4).to_string(index=False))
    print(rt.round(2).to_string(index=False))
    print(rt.groupby("day", observed=True)[["routes", "old_routes", "trips", "buses", "own_buses", "km", "late"]].mean().round(1))
    convergence()

