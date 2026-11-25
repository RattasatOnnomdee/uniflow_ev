"""Sensitivity of each algorithm to its own parameters (advisor 2026-11-24: "understand the parameters", fairness).

None of the parameters were tuned for any algorithm. Here the two main parameters of EVERY algorithm (SA included)
are changed one at a time, to a lower and a higher value; everything else stays as in the main experiment
(lambda = (0.5, 0.5), budget 2,000, POP 30, seeds 0-9). The base value comes from results/experiment_depot_routing_only/.

Questions:
  1. does a parameter change the result of its algorithm? (Friedman over low / base / high, paired by seed)
  2. if every algorithm gets its BEST setting found here, is the ranking still the same?
     (optimistic for every algorithm: the best setting is chosen on the same 10 seeds)

Output: results/param_sensitivity/
  runs.csv          one row per run (algo, param, value, seed, Z, ...); runs_partial.csv while running
  effect.csv        per algorithm and parameter: mean Z for each value, Friedman p
  best_ranking.csv  Friedman + mean rank when each algorithm uses its best setting
  report.txt, fig_params.png

Run:  python3 scripts/param_sensitivity.py            (runs what is missing, then analyses)
      python3 scripts/param_sensitivity.py analyse
"""
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "results" / "experiment_depot_routing_only"
OUT = ROOT / "results" / "param_sensitivity"
BUDGET, RUNS = 2000, 10

# algorithm -> parameter (module variable in algorithms.py) -> (base, low, high)
GRID = {
    "SA":  {"SA_T_END_RATIO": (0.01, 0.1, 0.001),   # cooling: end temperature / start temperature
            "SA_CALIBRATE": (20, 10, 50)},           # moves used to set the start temperature
    "GA":  {"GA_PMUT": (0.7, 0.3, 1.0),              # mutation probability
            "GA_TOUR": (3, 2, 5)},                   # tournament size (selection pressure)
    "PSO": {"PSO_W": (0.6, 0.3, 0.9),                # probability of a random move (exploration)
            "PSO_C1C2": (0.4, 0.2, 0.6)},            # c1 = c2: probability of copying from pbest / gbest
    "ACO": {"ACO_BETA": (2.0, 1.0, 4.0),             # weight of distance heuristic
            "ACO_RHO": (0.1, 0.05, 0.3)},            # pheromone evaporation
}


def one_run(args):
    algo, param, value, seed = args
    import algorithms
    import simulate
    from model import LAMBDA, load_data
    simulate.LAMBDA = LAMBDA
    if param == "PSO_C1C2":
        algorithms.PSO_C1 = algorithms.PSO_C2 = value
    else:
        setattr(algorithms, param, value)
    data = load_data()
    t0 = time.time()
    r = algorithms.ALGORITHMS[algo](data, BUDGET, seed)
    f = simulate.evaluate(r["best"], data, seeds=simulate.SEEDS_FINAL)
    print(f"done {algo} {param}={value} seed {seed}: Z {f['Z']:.4f} ({time.time() - t0:.0f}s)", flush=True)
    return dict(algo=algo, param=param, value=value, seed=seed, Z=f["Z"], late_rate=f["late_rate"],
                km=round(f["D"], 1), early_rate=f["early_rate"])


def run():
    """Run every missing (algorithm, parameter, value, seed). Each finished run is saved at once to
    runs_partial.csv, so a stopped run continues where it stopped; runs.csv is written when all are done."""
    if (OUT / "runs.csv").exists():
        return
    part = OUT / "runs_partial.csv"
    done = pd.read_csv(part) if part.exists() else pd.DataFrame(columns=["algo", "param", "value", "seed"])
    have = {(r.algo, r.param, float(r.value), int(r.seed)) for r in done.itertuples()}
    jobs = [(a, p, v, s) for s in range(RUNS) for a, ps in GRID.items() for p, vals in ps.items()
            for v in vals[1:] if (a, p, float(v), s) not in have]
    workers = max(1, (os.cpu_count() or 2) - 1)
    print(f"{len(jobs)} runs to do ({len(have)} already done), {workers} processes", flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for row in ex.map(one_run, jobs):
            pd.DataFrame([row]).to_csv(part, mode="a", header=not part.exists(), index=False)
    pd.read_csv(part).sort_values(["algo", "param", "value", "seed"]).to_csv(OUT / "runs.csv", index=False)


def analyse():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import stats
    runs = pd.read_csv(OUT / "runs.csv")
    main = pd.read_csv(MAIN / "runs.csv")
    base = []
    for a, ps in GRID.items():                     # base setting = the main experiment's runs
        for p, vals in ps.items():
            base.append(main[main.algo == a][["algo", "seed", "Z", "late_rate", "km", "early_rate"]]
                        .assign(param=p, value=vals[0]))
    allr = pd.concat([runs, *base], ignore_index=True)
    rep = []

    def say(*a):
        line = " ".join(str(x) for x in a)
        print(line)
        rep.append(line)

    rows = []
    for (a, p), g in allr.groupby(["algo", "param"]):
        t = g.pivot(index="seed", columns="value", values="Z")
        chi2, pv = stats.friedmanchisquare(*[t[c] for c in t.columns])
        b = GRID[a][p][0]
        m = t.mean()
        rows.append(dict(algo=a, param=p, base=b, low=GRID[a][p][1], high=GRID[a][p][2],
                         Z_low=round(m[GRID[a][p][1]], 4), Z_base=round(m[b], 4), Z_high=round(m[GRID[a][p][2]], 4),
                         best_value=m.idxmin(), chi2=round(chi2, 2), p=round(pv, 4), significant=pv < 0.05))
    eff = pd.DataFrame(rows)
    eff.to_csv(OUT / "effect.csv", index=False)
    say("effect of each parameter (one at a time; mean Z of 10 seeds; Friedman over low/base/high):")
    say(eff.to_string(index=False))

    # each algorithm with its best single setting (including base)
    best = {}
    for a in GRID:
        cand = allr[allr.algo == a].groupby(["param", "value"]).Z.mean()
        (p, v) = cand.idxmin()
        best[a] = (p, v, cand.min())
    say("\nbest setting found per algorithm (optimistic: chosen on the same seeds):")
    for a, (p, v, z) in best.items():
        say(f"  {a}: {p} = {v}  mean Z {z:.4f}  (base {main[main.algo == a].Z.mean():.4f})")
    t = pd.DataFrame({a: allr[(allr.algo == a) & (allr.param == p) & (allr.value == v)].set_index("seed").Z
                      for a, (p, v, _) in best.items()})
    chi2, pv = stats.friedmanchisquare(*[t[c] for c in t.columns])
    rk = t.rank(axis=1).mean().sort_values()
    out = pd.DataFrame([dict(chi2=round(chi2, 2), p=pv, order=" < ".join(rk.index),
                             **{f"rank_{k}": round(v, 2) for k, v in rk.items()},
                             **{f"Z_{k}": round(t[k].mean(), 4) for k in t.columns})])
    pairs = []
    others = [c for c in t.columns if c != rk.index[0]]
    for c in others:
        pairs.append(f"{rk.index[0]} vs {c}: better in {int((t[rk.index[0]] < t[c]).sum())}/10, "
                     f"Wilcoxon p {stats.wilcoxon(t[rk.index[0]], t[c]).pvalue:.4f}")
    out.to_csv(OUT / "best_ranking.csv", index=False)
    say(f"\nranking with every algorithm at its best setting: {out.order[0]}  (Friedman chi2 {chi2:.2f}, p {pv:.2g})")
    for line in pairs:
        say("  " + line)

    fig, axes = plt.subplots(2, 4, figsize=(16, 7))
    for ax, ((a, p), g) in zip(axes.T.flat, allr.groupby(["algo", "param"])):
        m = g.groupby("value").Z.agg(["mean", "std"])
        ax.errorbar(m.index.astype(str), m["mean"], m["std"], marker="o", capsize=3)
        ax.axhline(main[main.algo == "SA"].Z.mean(), color="grey", ls="--", lw=1)
        ax.set_title(f"{a}: {p} (base {GRID[a][p][0]})", fontsize=10)
        ax.set_ylabel("Z")
    fig.suptitle("Parameter sensitivity, λ = (0.5, 0.5), budget 2,000, 10 seeds (dashed = SA base)")
    fig.tight_layout()
    fig.savefig(OUT / "fig_params.png", dpi=130)
    (OUT / "report.txt").write_text("\n".join(rep) + "\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if not (len(sys.argv) > 1 and sys.argv[1] == "analyse"):
        run()
    analyse()
