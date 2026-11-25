"""Are the algorithms really different, or is it luck?

Data: final Z of each run in <results folder>/runs.csv (4 algorithms x 10 runs: SA, GA, PSO, ACO).
Run k of every algorithm uses the same seed k, so the runs are paired by seed ("blocks").

1. Friedman test (all algorithms at once, non-parametric, paired by seed)
   H0: all algorithms perform the same.  p < 0.05 -> at least one is different.
   Also reports the mean rank of each algorithm (1 = best in that seed).
2. Wilcoxon signed-rank test for every pair (paired by seed), with Holm correction
   because we test 6 pairs at once (more tests = more chance of a false "difference").

Non-parametric tests are used because Z is not normally distributed and we only have 10 runs.

Output: <results folder>/stats_friedman.csv, stats_pairs.csv
Run:  python3 scripts/stats.py [results folder]
"""
import itertools
import sys
from pathlib import Path

import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]


def holm(pvals):
    """Holm-Bonferroni: sort p-values, multiply the i-th smallest by (m - i), keep them increasing."""
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj, running = [0.0] * len(pvals), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = running
    return adj


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "experiment_depot_routing_only"
    runs = pd.read_csv(folder / "runs.csv")
    table = runs.pivot(index="seed", columns="algo", values="Z")       # rows = seed, columns = algorithm

    stat, p = stats.friedmanchisquare(*[table[a] for a in table.columns])
    ranks = table.rank(axis=1).mean().sort_values()
    fried = pd.DataFrame({"mean_rank": ranks.round(2), "mean_Z": table.mean()[ranks.index].round(4)})
    print(f"Friedman: chi2 = {stat:.2f}, p = {p:.2e}  ->  "
          f"{'algorithms are different' if p < 0.05 else 'no significant difference'} (alpha 0.05)")
    print(fried.to_string())
    fried.assign(chi2=round(stat, 3), p=p).to_csv(folder / "stats_friedman.csv")

    rows = []
    for a, b in itertools.combinations(ranks.index, 2):
        w, pw = stats.wilcoxon(table[a], table[b])
        rows.append(dict(A=a, B=b, mean_Z_A=table[a].mean(), mean_Z_B=table[b].mean(),
                         A_better_in=int((table[a] < table[b]).sum()), W=w, p=pw))
    pairs = pd.DataFrame(rows)
    pairs["p_holm"] = holm(list(pairs["p"]))
    pairs["significant"] = pairs["p_holm"] < 0.05
    print("\nWilcoxon signed-rank, paired by seed, Holm-corrected:")
    print(pairs.round(4).to_string(index=False))
    pairs.to_csv(folder / "stats_pairs.csv", index=False)


if __name__ == "__main__":
    main()
