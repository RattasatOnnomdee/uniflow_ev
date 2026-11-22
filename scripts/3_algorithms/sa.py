"""Simulated Annealing (Kirkpatrick et al. 1983) for the bus routes (problem.RouteProblem).

One schedule at a time. Each step changes the current schedule a little (a "neighbour"):
  GENES genes (default 1) of one random bus line: half the time a random new value, half a small
  step (the same move as GA mutation); genes="line" redraws a whole bus line.
A better neighbour is always accepted; a worse one with probability exp(-dF / T) (Metropolis), so
early on (T high) the search can leave a poor area, later (T low) it only improves.

Temperature:
  T0     chosen from the problem: from the start, 30 random neighbours give the average worsening
         dF+, and T0 = -dF+ / ln(P0) so that a typical worse move is accepted with probability P0
         (Ben-Ameur 2004). The fitness is the 0-100 score of problem.py (late and buses, weighted).
  cooling geometric: T <- alpha * T after STEPS (20, tuned) new neighbours; alpha is set so that T falls to
         T_END * T0 when the 4,000-evaluation budget is used, and at most T_LAST = 0.1 (well below
         one bus, 1.7 points with equal weights), so at the end only improvements are accepted.
Neighbours already seen are free (cache) and do not use the budget.
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other


from search_common import BUDGET, Counter

P0, STEPS, T_END, GENES = 0.8, 20, 1e-5, 1   # STEPS 20: tuned (scripts/5_tuning/tune_algo.py), textbook 50
T_LAST = 0.1                                 # highest end temperature (fitness units: score 0-100, one bus = 1.7 with equal weights)


def neighbour(problem, x, rng, genes=GENES):
    y = x.copy()
    gs = problem.group
    g = rng.integers(problem.size // gs)
    idx = np.arange(g * gs, g * gs + gs)
    if genes == "line":
        y[idx] = rng.integers(problem.lo[idx], problem.hi[idx] + 1)
        return problem.clip(y)
    for j in rng.choice(idx, min(int(genes), gs), replace=False):
        span = problem.hi[j] - problem.lo[j]
        if rng.random() < 0.5 or span < 2:
            y[j] = rng.integers(problem.lo[j], problem.hi[j] + 1)
        else:
            y[j] += rng.choice([-1, 1]) * rng.integers(1, max(2, span // 4 + 1))
    return problem.clip(y)


def run(problem, seed=0, budget=BUDGET, p0=P0, steps=STEPS, t_end=T_END, genes=GENES):
    rng = np.random.default_rng(seed)
    c = Counter(problem, budget)
    x = problem.clip(problem.random(rng))
    fx = c.f(x)
    worse = [d for d in (c.f(neighbour(problem, x, rng, genes)) - fx for _ in range(30)) if d > 0]
    T0 = -np.mean(worse) / np.log(p0) if worse else 1.0
    levels = max(1, (budget - c.used) // steps)
    # end temperature: T_END x T0, but never above T_LAST (one bus = 1 is then accepted with e^-10);
    # needed since a random start's worse moves can include the penalty for more than 30 buses
    alpha = min(t_end, T_LAST / T0) ** (1.0 / levels)
    T, n_at_T, tries = T0, 0, 0
    while not c.done and tries < 50 * budget:
        tries += 1
        y = neighbour(problem, x, rng, genes)
        used = c.used
        fy = c.f(y)
        d = fy - fx
        if d <= 0 or rng.random() < np.exp(-d / T):
            x, fx = y, fy
        if c.used > used:                    # temperature falls with the budget, not with free re-visits
            n_at_T += 1
            if n_at_T >= steps:
                T, n_at_T = T * alpha, 0
    res = c.result("SA")
    res["T0"] = float(T0)
    return res
