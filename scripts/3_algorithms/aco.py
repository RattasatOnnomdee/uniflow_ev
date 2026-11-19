"""Ant Colony Optimization, MAX-MIN Ant System (Stützle & Hoos 2000; Dorigo & Stützle 2004)
for one day's schedule (encoding.DayProblem).

Every gene j has a pheromone value tau[j][v] for each value v it can take. An ant builds a schedule
gene by gene, choosing value v with probability  tau[j][v]^ALPHA / sum.  After each round of ANTS ants:
  evaporation   tau <- (1 - RHO) * tau
  deposit       the round's best ant (every GB_EVERY rounds: the best ant so far) adds 1 to the
                pheromone of every value it chose, so values in good schedules become more likely
  limits        tau stays in [tau_min, tau_max] (the "MAX-MIN" part, stops the colony from locking
                onto one schedule too early):
                tau_max = 1 / RHO  (the level reached if the same ant deposited every round)
                tau_min = tau_max (1 - P_BEST^(1/n)) / ((avg - 1) P_BEST^(1/n)),  n genes, avg values
                per gene; P_BEST = chance to rebuild the best schedule once the colony has converged
  start         tau = tau_max everywhere (every value equally likely, a random start like the others)
  restart       if a whole round only rebuilds schedules already seen, tau is reset to tau_max
Heuristic information (eta):
  default  none (eta = 1, BETA has no effect): the other 3 algorithms start with no problem-specific
           knowledge either (the team decided against greedy starts), so the main comparison is fair.
  heuristic=True  (extra run, to show what it adds): for a line's "shape" gene, eta = 1 + number of
           students of that class slot the route can carry directly (home stop -> class stop), scaled
           to [0, 1]; probability ~ tau^ALPHA * eta^BETA. Other genes keep eta = 1.
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other

from search_common import BUDGET, Counter

ANTS, ALPHA, BETA, RHO, P_BEST, GB_EVERY = 40, 1.0, 2.0, 0.1, 0.05, 5   # textbook values kept: tuning found no clear gain (docs 11.3)


def shape_eta(problem):
    """eta per gene (None = 1): riders a shape can carry in its class slot, scaled to (0, 1]."""
    import sim
    eta = [None] * problem.size
    if problem.group != 4:
        return eta
    cache = {}
    for g, (start, names) in enumerate(problem.lines):
        if start not in cache:
            r = problem.riders[problem.riders["start_time"].map(sim.to_min) == start]
            od = r.groupby(["home_stop", "dest_stop"]).size()
            v = np.array([1.0 + sum(od[p] for p in problem._covers(n, od)) for n in names])
            cache[start] = v / v.max()
        eta[4 * g] = cache[start]
    return eta


def run(problem, seed=0, budget=BUDGET, ants=ANTS, alpha=ALPHA, beta=BETA, rho=RHO, p_best=P_BEST,
        gb_every=GB_EVERY, heuristic=False):
    rng = np.random.default_rng(seed)
    c = Counter(problem, budget)
    lo, hi = problem.lo, problem.hi
    sizes = hi - lo + 1
    n = problem.size
    tau_max = 1.0 / rho
    root = p_best ** (1.0 / n)
    tau_min = tau_max * (1 - root) / ((sizes.mean() - 1) * root)
    tau = [np.full(s, tau_max) for s in sizes]
    eta = shape_eta(problem) if heuristic else [None] * n
    best_x, best_f = None, float("inf")
    rounds = 0
    while not c.done and rounds < 20 * budget:
        rounds += 1
        used = c.used
        A = np.empty((ants, n), dtype=int)
        for j in range(n):
            p = tau[j] ** alpha if eta[j] is None else tau[j] ** alpha * eta[j] ** beta
            A[:, j] = lo[j] + rng.choice(sizes[j], size=ants, p=p / p.sum())
        F = np.array([c.f(x) for x in A])
        i = int(np.argmin(F))
        if F[i] < best_f:
            best_x, best_f = A[i].copy(), F[i]
        dep = best_x if rounds % gb_every == 0 else A[i]
        for j in range(n):
            tau[j] *= (1 - rho)
            tau[j][dep[j] - lo[j]] += 1.0
            np.clip(tau[j], tau_min, tau_max, out=tau[j])
        if c.used == used:                                   # colony has converged: restart pheromone
            tau = [np.full(s, tau_max) for s in sizes]
    return c.result("ACO+h" if heuristic else "ACO")
