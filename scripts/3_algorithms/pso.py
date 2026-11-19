"""Particle Swarm Optimization (Kennedy & Eberhart 1995; inertia weight: Shi & Eberhart 1998)
for one day's schedule (encoding.DayProblem).

SWARM particles move in real numbers inside [lo, hi]; a particle is scored at its rounded position
(problem.clip), the usual way to use PSO on whole numbers.
  v <- w*v + c1*r1*(own best - x) + c2*r2*(swarm best - x)        r1, r2 ~ U(0,1) per gene
  x <- x + v
  w falls linearly from W0 to W1 over the budget (explore first, then settle)
  |v| <= VMAX * (hi - lo) per gene (stops particles flying across the whole range in one step)
  a particle that leaves [lo, hi] is put on the bound and its velocity there is set to 0
Rounding makes many particles land on schedules already seen (free, cache); if a whole round
gives nothing new, the worst half of the swarm restarts at random places so the budget is used.
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other

from search_common import BUDGET, Counter

SWARM, W0, W1, C1, C2, VMAX = 40, 0.9, 0.4, 1.5, 1.5, 0.2   # textbook values kept: tuning found no clear gain (docs 11.3)


def run(problem, seed=0, budget=BUDGET, swarm=SWARM, w0=W0, w1=W1, c1=C1, c2=C2, vmax=VMAX):
    rng = np.random.default_rng(seed)
    c = Counter(problem, budget)
    lo, hi = problem.lo.astype(float), problem.hi.astype(float)
    span = hi - lo
    vlim = np.maximum(vmax * span, 0.5)
    X = lo + rng.random((swarm, problem.size)) * (span + 1) - 0.5     # every whole value equally likely
    X = np.clip(X, lo, hi)
    V = (rng.random((swarm, problem.size)) * 2 - 1) * vlim
    F = np.array([c.f(x) for x in X])
    pbest, pbest_f = X.copy(), F.copy()
    g = int(np.argmin(pbest_f))
    rounds = 0
    while not c.done and rounds < 20 * budget:
        rounds += 1
        used = c.used
        w = w0 - (w0 - w1) * min(1.0, c.used / budget)
        r1, r2 = rng.random(X.shape), rng.random(X.shape)
        V = w * V + c1 * r1 * (pbest - X) + c2 * r2 * (pbest[g] - X)
        V = np.clip(V, -vlim, vlim)
        X = X + V
        out = (X < lo) | (X > hi)
        X = np.clip(X, lo, hi)
        V[out] = 0.0
        F = np.array([c.f(x) for x in X])
        better = F < pbest_f
        pbest[better], pbest_f[better] = X[better], F[better]
        g = int(np.argmin(pbest_f))
        if c.used == used:                                           # nothing new this round
            worst = np.argsort(pbest_f)[swarm // 2:]
            X[worst] = np.clip(lo + rng.random((len(worst), problem.size)) * (span + 1) - 0.5, lo, hi)
            V[worst] = (rng.random((len(worst), problem.size)) * 2 - 1) * vlim
    return c.result("PSO")
