"""Analysis of the weight sweep (docs/fitness_function_analysis.md, sections 5 and 8).

Input:  results/weight_sweep/lambda_<l1>/runs.csv, archive.csv   (python3 scripts/run_experiment.py 2000 10 <l1>)
Output: results/weight_sweep/
  summary_by_lambda.csv     mean and SD of every metric, per lambda and algorithm (all 10 runs, none left out)
  ranking_by_lambda.csv     Friedman test and mean rank per lambda (is the algorithm ranking the same for every lambda?)
  pairs_by_lambda.csv       Wilcoxon signed-rank + Holm per lambda
  pareto_front.csv          non-dominated final solutions (late rate vs km per day, 10-seed evaluation)
  tradeoff.csv              correlations late vs km, late vs wait, km vs wait
  report.txt                the numbers quoted in the report, incl. the knee point and the lambda range that picks it
  fig_lambda_effect.png, fig_pareto.png

Knee rule (fixed before looking at the results, section 5 of the analysis):
  axes = the two terms of Z: x = f_D = 1 - D_min / km, y = f_late = late rate (both 0-1, 2026-11-25;
  before: x = km / D_old); front ends = lowest late rate and lowest km;
  knee = front point furthest from the straight line between the two ends.

Run:  python3 scripts/weight_sweep_analysis.py
"""
import itertools
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from model import D_MIN, load_data
from stats import holm

ROOT = Path(__file__).resolve().parents[1]
SWEEP = ROOT / "results" / "weight_sweep"
METRICS = ["Z", "late_rate", "f_D", "L", "km", "early_rate", "early_min_per_trip", "wait_mean_min", "wait_max_min", "buses", "B",
           "skipped_departures"]


def load():
    runs, arch = [], []
    for d in sorted(SWEEP.glob("lambda_*")):
        if (d / "runs.csv").exists():
            runs.append(pd.read_csv(d / "runs.csv"))
        if (d / "archive.csv").exists():
            a = pd.read_csv(d / "archive.csv")
            a["lambda1"] = float(d.name.split("_")[1])
            arch.append(a)
    return pd.concat(runs, ignore_index=True), (pd.concat(arch, ignore_index=True) if arch else None)


def pareto(df, x="km", y="late_rate"):
    """Rows not dominated by any other row (lower is better on both)."""
    p = df.sort_values([x, y]).reset_index(drop=True)
    keep, best = [], np.inf
    for i, r in p.iterrows():
        if r[y] < best - 1e-12:
            keep.append(i)
            best = r[y]
    return p.loc[keep]


def knee(front):
    x = (1 - D_MIN / front["km"]).to_numpy()
    y = front["late_rate"].to_numpy()
    if len(front) < 3:
        return front.index[0], np.zeros(len(front))
    (x1, y1), (x2, y2) = (x[0], y[0]), (x[-1], y[-1])         # lowest km end, lowest late end
    dist = np.abs((y2 - y1) * x - (x2 - x1) * y + x2 * y1 - y2 * x1) / np.hypot(y2 - y1, x2 - x1)
    return front.index[int(np.argmax(dist))], dist


def main():
    runs, arch = load()
    N = load_data().N
    rep = []

    def say(*a):
        line = " ".join(str(x) for x in a)
        print(line)
        rep.append(line)

    lams = sorted(runs.lambda1.unique())
    say(f"lambda1 values: {lams}; runs: {len(runs)} ({runs.groupby('lambda1').size().to_dict()}); "
        f"all final solutions drivable: {bool(runs.feasible.all())}")

    # ---------------------------------------------------------------- per lambda and algorithm
    summ = runs.groupby(["lambda1", "algo"])[METRICS].agg(["mean", "std"]).round(4)
    summ.columns = [f"{a}_{b}" for a, b in summ.columns]
    summ.to_csv(SWEEP / "summary_by_lambda.csv")
    say("\nmean of 10 runs per lambda (all algorithms pooled):")
    pooled = runs.groupby("lambda1")[["late_rate", "km", "f_D", "early_rate", "early_min_per_trip", "wait_mean_min",
                                                         "wait_max_min", "buses"]].mean().round(3)
    say(pooled.to_string())

    # ---------------------------------------------------------------- ranking stability
    rank_rows, pair_rows = [], []
    for l1 in lams:
        t = runs[runs.lambda1 == l1].pivot(index="seed", columns="algo", values="Z").dropna()
        if len(t) < 3 or t.shape[1] < 3:
            continue
        chi2, p = stats.friedmanchisquare(*[t[c] for c in t.columns])
        ranks = t.rank(axis=1).mean().sort_values()
        rank_rows.append(dict(lambda1=l1, chi2=round(chi2, 2), p=p, order=" < ".join(ranks.index),
                              **{f"rank_{k}": round(v, 2) for k, v in ranks.items()}))
        pairs = list(itertools.combinations(sorted(t.columns), 2))
        ps = []
        for a, b in pairs:
            try:
                ps.append(stats.wilcoxon(t[a], t[b]).pvalue)
            except ValueError:
                ps.append(1.0)
        for (a, b), pv, ph in zip(pairs, ps, holm(ps)):
            pair_rows.append(dict(lambda1=l1, A=a, B=b, mean_Z_A=t[a].mean(), mean_Z_B=t[b].mean(),
                                  A_better_in=int((t[a] < t[b]).sum()), p=pv, p_holm=ph, significant=ph < 0.05))
    ranking = pd.DataFrame(rank_rows)
    ranking.to_csv(SWEEP / "ranking_by_lambda.csv", index=False)
    pd.DataFrame(pair_rows).to_csv(SWEEP / "pairs_by_lambda.csv", index=False)
    say("\nalgorithm ranking per lambda (Friedman on Z, mean rank, lower = better):")
    say(ranking[["lambda1", "chi2", "p", "order"]].to_string(index=False))

    # ---------------------------------------------------------------- Pareto front of final solutions
    fin = runs.assign(f_D=1 - D_MIN / runs.km)
    front = pareto(fin)
    k, dist = knee(front)
    front = front.assign(knee_distance=np.round(dist, 4), knee=front.index == k)
    front.to_csv(SWEEP / "pareto_front.csv", index=False)
    say(f"\nPareto front of the {len(fin)} final solutions (late rate vs km/day): {len(front)} points")
    say(front[["lambda1", "algo", "seed", "late_rate", "km", "f_D", "early_rate", "wait_mean_min",
               "knee"]].round(4).to_string(index=False))
    kp = front.loc[k]
    # which lambda would pick each front point (weighted sum over the front, fine grid)
    grid = np.round(np.arange(0.01, 1.0, 0.01), 2)
    pick = [front.index[int(np.argmin(g * front.late_rate + (1 - g) * front.f_D))] for g in grid]
    knee_l = [g for g, i in zip(grid, pick) if i == k]
    r = lambda g: (1 - g) * D_MIN / kp.km ** 2 * N / g           # 1 km/day in late trips, at the knee's km
    say(f"\nknee: {kp.algo} seed {int(kp.seed)} (found with lambda1 = {kp.lambda1}): late {kp.late_rate:.2%}, "
        f"{kp.km:.0f} km/day, f_D {kp.f_D:.3f}, early >10 min {kp.early_rate:.1%}")
    if knee_l:
        say(f"  weighted sum picks the knee for lambda1 in [{min(knee_l):.2f}, {max(knee_l):.2f}] "
            f"(at the knee 1 km/day = {r(max(knee_l)):.2f} to {r(min(knee_l)):.2f} late trips per week)")
    else:
        say("  the knee is not on the convex hull of the front: no weighted sum picks it (epsilon-constraint needed)")

    # ---------------------------------------------------------------- trade-offs
    rows = []
    for name, df in [("final solutions, all lambda", fin)] + \
                    [(f"final, lambda1={l1}", fin[fin.lambda1 == l1]) for l1 in lams]:
        rows.append(dict(set=name, n=len(df),
                         late_vs_km=df.late_rate.corr(df.km, method="spearman"),
                         late_vs_wait=df.late_rate.corr(df.wait_mean_min, method="spearman"),
                         km_vs_wait=df.km.corr(df.wait_mean_min, method="spearman"),
                         late_vs_E=df.late_rate.corr(df.early_min_per_trip, method="spearman"),
                         late_vs_early_rate=df.late_rate.corr(df.early_rate, method="spearman")))
    tr = pd.DataFrame(rows).round(3)
    tr.to_csv(SWEEP / "tradeoff.csv", index=False)
    say("\nSpearman correlations:")
    say(tr.to_string(index=False))

    # ---------------------------------------------------------------- figures
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
    for algo, g in runs.groupby("algo"):
        m = g.groupby("lambda1").agg(late=("late_rate", "mean"), late_sd=("late_rate", "std"),
                                     km=("km", "mean"), km_sd=("km", "std"), w=("wait_mean_min", "mean"))
        ax[0].errorbar(m.index, m.late * 100, m.late_sd * 100, label=algo, capsize=3, marker="o")
        ax[1].errorbar(m.index, m.km, m.km_sd, label=algo, capsize=3, marker="o")
        ax[2].plot(m.index, m.w, label=algo, marker="o")
    ax[0].set(xlabel="λ1 (weight of late students)", ylabel="late trips (%)", title="Late rate vs λ1")
    ax[1].set(xlabel="λ1", ylabel="km per day", title="Distance vs λ1")
    ax[2].set(xlabel="λ1", ylabel="minutes", title="Mean wait at building before class")
    ax[0].legend()
    fig.tight_layout()
    fig.savefig(SWEEP / "fig_lambda_effect.png", dpi=130)

    fig, ax = plt.subplots(figsize=(8, 6))
    if arch is not None:
        ax.scatter(arch.km, arch.late_rate * 100, s=2, c="lightgrey", label="all evaluated (3 seeds)")
    sc = ax.scatter(fin.km, fin.late_rate * 100, c=fin.lambda1, cmap="viridis", s=18, label="final (10 seeds)")
    ax.plot(front.km, front.late_rate * 100, "r-o", ms=4, label="Pareto front")
    ax.scatter([kp.km], [kp.late_rate * 100], s=160, facecolors="none", edgecolors="red", lw=2, label="knee")
    plt.colorbar(sc, label="λ1")
    ax.set(xlabel="km per day (road network)", ylabel="late trips (%)", title="Late rate vs distance")
    ax.set_ylim(0, min(100, fin.late_rate.max() * 130))
    ax.legend()
    fig.tight_layout()
    fig.savefig(SWEEP / "fig_pareto.png", dpi=130)

    (SWEEP / "report.txt").write_text("\n".join(rep) + "\n")
    print(f"\nsaved {SWEEP}")


if __name__ == "__main__":
    main()
