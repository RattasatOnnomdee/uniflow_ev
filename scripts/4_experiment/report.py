"""Tables and figures from the experiment (after run_experiment.py and replicate.py).

The score of a run is its search score F (fixed random draws). The late % reported for comparison is
the mean over the replications (replicate.py: new random draws and new dorm assignment each time).

Output (results/experiment/):
  summary.csv            per headway x method: search score F, late % (replications), buses, occupancy
  stats.csv              Friedman test and pairwise Wilcoxon (Holm) on F, seeds as blocks; RS included
  best_routes.csv        the best solution at each headway (lowest F)
  timetable_H<h>.xlsx    the best solution as a train-style timetable, one sheet per period of the day
  late_by_day_H<h>.csv   late riders of the best solution by day and class start time (search draws)
  fig_box.png            F of every run, per method and headway (dashed: old routes)
  fig_convergence.png    best F so far vs evaluations (mean of the seeds)
  fig_tradeoff.png       late % (replications) vs buses: best solution per headway and the old routes
  fig_graph_H<h>.png     the best routes drawn as a graph

Run: python3 scripts/4_experiment/report.py
"""
import itertools
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]

import plots  # noqa: E402
import problem  # noqa: E402
import sim  # noqa: E402
from build_demand import MARGIN_MIN  # noqa: E402

OUT = sim.ROOT / "results" / "experiment"
METHODS = ["GA", "SA", "PSO", "ACO", "RS"]
COLORS = {"GA": "#1f77b4", "SA": "#ff7f0e", "PSO": "#2ca02c", "ACO": "#d62728", "RS": "#9467bd",
          "old routes": "#7f7f7f"}
PERIODS = [("07:00", "10:00"), ("10:00", "13:00"), ("13:00", "16:30")]


def holm(p):
    order = np.argsort(p)
    adj, run = np.empty(len(p)), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(p) - rank) * p[i]))
        adj[i] = run
    return adj


def load():
    runs = pd.read_csv(OUT / "runs.csv", encoding="utf-8-sig")
    base = pd.read_csv(OUT / "baseline.csv", encoding="utf-8-sig")
    hist = pd.read_csv(OUT / "histories.csv")
    rep_f = OUT / "replications.csv"
    reps = pd.read_csv(rep_f, encoding="utf-8-sig") if rep_f.exists() else None
    return runs, base, hist, reps


def summary(runs, base, reps):
    g = runs.groupby(["headway", "algorithm"])
    s = pd.DataFrame({"runs": g.size(), "F_mean": g["F"].mean(), "F_sd": g["F"].std(), "F_best": g["F"].min(),
                      "buses_mean": g["buses"].mean(), "occupancy_pct_mean": g["occupancy_pct"].mean(),
                      "seconds_mean": g["seconds"].mean()}).reset_index()
    b = base.rename(columns={"F": "F_mean", "buses": "buses_mean", "occupancy_pct": "occupancy_pct_mean"})
    b["F_best"], b["runs"] = b["F_mean"], 1
    s = pd.concat([s, b[[c for c in s.columns if c in b.columns]]], ignore_index=True)
    if reps is not None:
        # late_pct_sd_runs: how much the result depends on the algorithm's seed;
        # late_pct_sd_reps: how much one solution's result varies over replications (mornings)
        per_run = reps.groupby(["headway", "algorithm", "seed"])["late_pct"].agg(["mean", "std"]).reset_index()
        r = per_run.groupby(["headway", "algorithm"]).agg(late_pct_mean=("mean", "mean"),
                                                         late_pct_sd_runs=("mean", "std"),
                                                         late_pct_sd_reps=("std", "mean"))
        s = s.merge(r.reset_index(), on=["headway", "algorithm"], how="left")
    order = {m: i for i, m in enumerate(METHODS + ["old routes"])}
    s = s.sort_values(["headway", "algorithm"], key=lambda c: c.map(order) if c.name == "algorithm" else -c)
    return s.round(3)


def statistics(runs):
    rows = []
    for h in sorted(runs["headway"].unique(), reverse=True):
        piv = runs[runs["headway"] == h].pivot(index="seed", columns="algorithm", values="F")
        algos = [a for a in METHODS if a in piv.columns]
        piv = piv[algos].dropna()
        if len(algos) >= 3 and len(piv) >= 2:
            st, p = stats.friedmanchisquare(*[piv[a] for a in algos])
            rows.append({"headway": h, "test": "Friedman", "pair": " vs ".join(algos), "stat": st, "p": p, "p_holm": p})
        pairs = list(itertools.combinations(algos, 2))
        res = [(np.nan, 1.0) if (piv[a] == piv[c]).all() else stats.wilcoxon(piv[a], piv[c]) for a, c in pairs]
        for (a, c), (st, p), pa in zip(pairs, res, holm(np.array([p for _, p in res]))):
            rows.append({"headway": h, "test": "Wilcoxon", "pair": f"{a} vs {c}", "stat": st, "p": p, "p_holm": pa,
                         "lower_median": a if piv[a].median() < piv[c].median() else c})
    return pd.DataFrame(rows)


def main():
    runs, base, hist, reps = load()
    headways = sorted(runs["headway"].unique(), reverse=True)
    methods = [m for m in METHODS if m in set(runs["algorithm"])]

    s = summary(runs, base, reps)
    s.to_csv(OUT / "summary.csv", index=False, encoding="utf-8-sig")
    print(s.to_string(index=False))
    st = statistics(runs)
    st.to_csv(OUT / "stats.csv", index=False)
    print("\n" + st.round(4).to_string(index=False))

    fig, axes = plt.subplots(1, len(headways), figsize=(4.8 * len(headways), 4))
    for ax, h in zip(np.atleast_1d(axes), headways):
        d = runs[runs["headway"] == h]
        ax.boxplot([d[d["algorithm"] == m]["F"] for m in methods], tick_labels=methods)
        old = base[base["headway"] == h]["F"].iloc[0]
        ax.axhline(old, color=COLORS["old routes"], ls="--", label=f"old routes ({old:.1f})")
        ax.set_title(f"a bus every {h} min"); ax.set_ylabel("score F (lower is better)"); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig_box.png", dpi=150); plt.close(fig)

    fig, axes = plt.subplots(1, len(headways), figsize=(4.8 * len(headways), 4))
    for ax, h in zip(np.atleast_1d(axes), headways):
        grid = np.arange(1, hist["evaluation"].max() + 1)
        for m in methods:
            curves = [np.interp(grid, d["evaluation"], d["best_F"])
                      for _, d in hist[(hist["headway"] == h) & (hist["algorithm"] == m)].groupby("seed")]
            if curves:
                ax.plot(grid, np.mean(curves, axis=0), label=m, color=COLORS[m])
        ax.set_title(f"a bus every {h} min"); ax.set_xlabel("evaluations"); ax.set_ylabel("best F so far (mean)")
        ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig_convergence.png", dpi=150); plt.close(fig)

    best_rows, trade = [], []
    for h in headways:
        best = runs[runs["headway"] == h].sort_values("F").iloc[0]
        P = problem.RouteProblem(sim.World(h))
        x = np.array(list(map(int, best["best_x"].split())))
        r = P.evaluate(x, detail=True)
        lines = P.decode(x)
        late_rep = np.nan
        if reps is not None:
            q = reps[(reps["headway"] == h) & (reps["algorithm"] == best["algorithm"]) & (reps["seed"] == best["seed"])]
            late_rep = q["late_pct"].mean()
            old_rep = reps[(reps["headway"] == h) & (reps["algorithm"] == "old routes")]["late_pct"].mean()
        else:
            old_rep = base[base["headway"] == h]["late_pct"].iloc[0]
        best_rows.append({"headway": h, "algorithm": best["algorithm"], "seed": best["seed"], "F": best["F"],
                          "late_pct_search": round(100 * r["late"] / r["riders"], 2),
                          "late_pct_replications": round(late_rep, 2), "buses": r["buses"],
                          "occupancy_pct": round(100 * r["occupancy"], 1), "routes": best["routes"]})
        trade.append((h, "new", late_rep if reps is not None else 100 * r["late"] / r["riders"], r["buses"]))
        trade.append((h, "old", old_rep, base[base["headway"] == h]["buses"].iloc[0]))

        with pd.ExcelWriter(OUT / f"timetable_H{h}.xlsx") as xw:
            for a, b in PERIODS:
                plots.timetable(P.world, lines, a, b).to_excel(xw, sheet_name=f"{a.replace(':', '')}-{b.replace(':', '')}")

        det = r["detail"]
        det["start"] = (det["deadline_min"] + MARGIN_MIN).map(plots.hhmm)
        lt = det.pivot_table(index="start", columns="day", values="late", aggfunc="sum", fill_value=0)
        lt[[d for d in sim.WEEKDAYS if d in lt.columns]].to_csv(OUT / f"late_by_day_H{h}.csv", encoding="utf-8-sig")

        fig, ax = plt.subplots(figsize=(8, 7.5))
        plots.draw_graph(P.world, lines, ax, title=f"Best routes, a bus every {h} min ({best['algorithm']}): "
                                                   f"{r['buses']} buses")
        fig.tight_layout(); fig.savefig(OUT / f"fig_graph_H{h}.png", dpi=150); plt.close(fig)
    pd.DataFrame(best_rows).to_csv(OUT / "best_routes.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(6, 4.5))
    for kind, c, m in (("new", "#1f77b4", "o"), ("old", COLORS["old routes"], "s")):
        q = [t for t in trade if t[1] == kind]
        ax.plot([t[3] for t in q], [t[2] for t in q], marker=m, color=c,
                label="best new routes" if kind == "new" else "old routes")
        for h, _, late, bus in q:
            ax.annotate(f"every {h} min", (bus, late), xytext=(5, 5), textcoords="offset points", fontsize=8)
    ax.set_xlabel("buses needed"); ax.set_ylabel("late student-days (%, mean of replications)")
    ax.grid(alpha=0.3); ax.legend(); ax.set_title("More frequent buses: fewer late students, more buses")
    fig.tight_layout(); fig.savefig(OUT / "fig_tradeoff.png", dpi=150); plt.close(fig)
    print("\n" + pd.DataFrame(best_rows).to_string(index=False))


if __name__ == "__main__":
    main()
