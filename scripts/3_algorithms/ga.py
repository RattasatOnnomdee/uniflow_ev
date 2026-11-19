"""Genetic Algorithm (Holland 1975) for one day's schedule (encoding.DayProblem).

  population  POP (40): generations until the 4,000-evaluation budget is used (about 100)
  selection   tournament of TOUR (3): the lowest fitness of TOUR random schedules wins
  crossover   uniform over bus lines, probability PC (0.9) (a line's genes stay together: problem.group)
  mutation    each gene with probability MUT/L (L = genes of the day): half the time a random new
              value, half the time a small step
  elitism     the ELITE (2) best schedules always survive
Defaults are textbook values; scripts/5_tuning/tune_algo.py tests them (docs, section 8.6).
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(p) for p in sorted(Path(__file__).resolve().parents[1].glob("[0-9]_*")) if str(p) not in sys.path]   # step folders 1_data ... 8_web import each other

from search_common import BUDGET, Counter

POP, TOUR, PC, ELITE, MUT = 40, 3, 0.9, 2, 1.0   # textbook values kept: tuning found no clear gain (docs 11.3)


def run(problem, seed=0, budget=BUDGET, pop=POP, tour=TOUR, pc=PC, elite=ELITE, mut=MUT):
    rng = np.random.default_rng(seed)
    c = Counter(problem, budget)
    L, GS = problem.size, problem.group
    G = L // GS
    span = problem.hi - problem.lo
    P = np.array([problem.random(rng) for _ in range(pop)])
    fit = np.array([c.f(x) for x in P])

    def pick():
        idx = rng.choice(pop, tour, replace=False)
        return P[idx[np.argmin(fit[idx])]]

    stall = 0
    while not c.done and stall < 50:
        used = c.used
        order = np.argsort(fit)
        children = [P[i].copy() for i in order[:elite]]
        while len(children) < pop:
            a, b = pick(), pick()
            child = a.copy()
            if rng.random() < pc:
                take_b = np.repeat(rng.random(G) < 0.5, GS)
                child[take_b] = b[take_b]
            m = rng.random(L) < mut / L
            reset = m & (rng.random(L) < 0.5)
            step = m & ~reset
            child[reset] = rng.integers(problem.lo[reset], problem.hi[reset] + 1)
            child[step] += rng.choice([-1, 1], step.sum()) * rng.integers(1, np.maximum(2, span[step] // 4 + 1))
            children.append(problem.clip(child))
        P = np.array(children)
        fit = np.array([c.f(x) for x in P])
        stall = stall + 1 if c.used == used else 0          # a whole generation of already-seen schedules
    return c.result("GA")
