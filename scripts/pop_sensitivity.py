"""Population-size sensitivity (advisor 2026-11-24: "understand the parameters", fair comparison).

The main experiment uses POP = 30 for GA, PSO and ACO (SA has no population). Here GA, PSO and ACO are run again
with POP = 20 and 50 (same budget 2,000, same seeds 0-9, same lambda = (0.5, 0.5)); POP = 30 is taken from
results/experiment_depot_routing_only/. A bigger population = fewer generations/rounds for the same budget
(2,000 / POP), so the question is: does the result or the ranking of the algorithms depend on POP?

Output: results/pop_sensitivity/
  pop_<n>/runs.csv       one row per run (same columns as run_experiment.py)
  summary.csv            mean and SD of Z, late rate, km per algorithm and POP
  ranking.csv            Friedman test over GA, PSO, ACO (+ SA from the main run) for each POP
  pop_effect.csv         per algorithm: Friedman test over POP 20 / 30 / 50 (paired by seed)
  report.txt, fig_pop.png

Run:  python3 scripts/pop_sensitivity.py            (runs what is missing, then analyses)
      python3 scripts/pop_sensitivity.py analyse    (analysis only)
"""
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "results" / "experiment_depot_routing_only"
OUT = ROOT / "results" / "pop_sensitivity"
POPS = [20, 50]                     # 30 = main experiment
ALGOS = ["GA", "PSO", "ACO"]
BUDGET, RUNS = 2000, 10


def one_run(args):
    name, seed, pop = args
    import algorithms
    import simulate
    from model import LAMBDA, load_data
    simulate.LAMBDA = LAMBDA
    algorithms.GA_POP = algorithms.PSO_SWARM = algorithms.ACO_ANTS = pop     # the only change
    data = load_data()
    t0 = time.time()
    r = algorithms.ALGORITHMS[name](data, BUDGET, seed)
    secs = time.time() - t0
    f = simulate.evaluate(r["best"], data, seeds=simulate.SEEDS_FINAL, detail=True)
    print(f"done pop {pop} {name:4s} seed {seed}: Z {f['Z']:.4f} ({secs:.0f}s)", flush=True)
    return dict(algo=name, seed=seed, pop=pop, lambda1=LAMBDA[0], Z=f["Z"], late_rate=f["late_rate"], f_D=f["f_D"],
                early_rate=f["early_rate"], km=round(f["D"], 1), B=f["B"], evals=len(r["history"]),
                Z_search=r["Z"], seconds=round(secs, 1))


def run():
    jobs = [(a, s, p) for p in POPS if not (OUT / f"pop_{p}" / "runs.csv").exists()
            for s in range(RUNS) for a in ALGOS]
    if not jobs:
        return
    workers = max(1, (os.cpu_count() or 2) - 1)
    print(f"{len(jobs)} runs, {workers} processes", flush=True)
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(one_run, jobs))
    df = pd.DataFrame(rows)
    for p, g in df.groupby("pop"):
        (OUT / f"pop_{p}").mkdir(parents=True, exist_ok=True)
        g.sort_values(["algo", "seed"]).to_csv(OUT / f"pop_{p}" / "runs.csv", index=False)


def analyse():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import stats
    main = pd.read_csv(MAIN / "runs.csv").assign(pop=30)
    sa = main[main.algo == "SA"]
    runs = pd.concat([main[main.algo.isin(ALGOS)]] + [pd.read_csv(OUT / f"pop_{p}" / "runs.csv") for p in POPS],
                     ignore_index=True)
    rep = []

    def say(*a):
        line = " ".join(str(x) for x in a)
        print(line)
        rep.append(line)

    summ = runs.groupby(["algo", "pop"])[["Z", "late_rate", "km", "early_rate"]].agg(["mean", "std"]).round(4)
    summ.columns = [f"{a}_{b}" for a, b in summ.columns]
    summ.to_csv(OUT / "summary.csv")
    say("mean (SD) per algorithm and population, lambda = (0.5, 0.5), budget 2000, 10 seeds:")
    say(summ.to_string())
    say(f"\nSA (no population) for reference: Z {sa.Z.mean():.4f} ({sa.Z.std():.4f})")

    rows = []
    for algo in ALGOS:                                 # does POP change the result of one algorithm?
        t = runs[runs.algo == algo].pivot(index="seed", columns="pop", values="Z")
        chi2, p = stats.friedmanchisquare(*[t[c] for c in t.columns])
        best = t.mean().idxmin()
        rows.append(dict(algo=algo, chi2=round(chi2, 2), p=p, significant=p < 0.05, best_pop=int(best),
                         **{f"Z_pop{c}": round(t[c].mean(), 4) for c in t.columns}))
    eff = pd.DataFrame(rows)
    eff.to_csv(OUT / "pop_effect.csv", index=False)
    say("\neffect of population size per algorithm (Friedman over POP 20/30/50, paired by seed):")
    say(eff.to_string(index=False))

    rows = []
    for pop, g in runs.groupby("pop"):                 # is the ranking the same for every POP?
        t = pd.concat([g, sa]).pivot(index="seed", columns="algo", values="Z")
        chi2, p = stats.friedmanchisquare(*[t[c] for c in t.columns])
        r = t.rank(axis=1).mean().sort_values()
        rows.append(dict(pop=pop, chi2=round(chi2, 2), p=p, order=" < ".join(r.index),
                         **{f"rank_{k}": round(v, 2) for k, v in r.items()}))
    rk = pd.DataFrame(rows)
    rk.to_csv(OUT / "ranking.csv", index=False)
    say("\nranking of the 4 algorithms for each POP (SA has no population, same SA runs every time):")
    say(rk[["pop", "chi2", "p", "order"]].to_string(index=False))

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for algo, g in runs.groupby("algo"):
        m = g.groupby("pop").Z.agg(["mean", "std"])
        ax[0].errorbar(m.index, m["mean"], m["std"], marker="o", capsize=3, label=algo)
        ax[1].plot(m.index, g.groupby("pop").late_rate.mean() * 100, marker="o", label=algo)
    ax[0].axhline(sa.Z.mean(), color="grey", ls="--", label="SA (no population)")
    ax[0].set(xlabel="population size", ylabel="Z (mean ± SD, 10 seeds)", title="Z vs population (budget 2,000)")
    ax[1].set(xlabel="population size", ylabel="late trips (%)", title="Late rate vs population")
    ax[0].legend()
    fig.tight_layout()
    fig.savefig(OUT / "fig_pop.png", dpi=130)
    (OUT / "report.txt").write_text("\n".join(rep) + "\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if not (len(sys.argv) > 1 and sys.argv[1] == "analyse"):
        run()
    analyse()
